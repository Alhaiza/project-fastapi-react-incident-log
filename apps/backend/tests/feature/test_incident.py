"""Regression tests for the /incident CRUD API.

Run from apps/backend: ``python -m unittest discover -s tests -t . -v`` (pytest also works).
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import re
import sys
import unittest
import uuid

sys.argv = [sys.argv[0]]

from fastapi.testclient import TestClient  # noqa: E402

from api import app, settings  # noqa: E402
from auth.auth_handler import sign_jwt  # noqa: E402
from repositories.incident import IncidentRepository  # noqa: E402
from util.database import session_scope  # noqa: E402

GENERATED_CODE_REGEX = re.compile(r"^INC-(\d{4})-(\d{3,})$")


def _auth_headers() -> dict:
    if settings.JWT_ACTIVE:
        return {"Authorization": f"Bearer {sign_jwt('test-user', None, True)['token']}"}
    return {}


def _extract_sequence(code: str) -> tuple[int, int]:
    match = GENERATED_CODE_REGEX.match(code)
    if match is None:
        raise AssertionError(f"Incident code '{code}' does not match INC-<YYYY>-<SEQ>")
    return int(match.group(1)), int(match.group(2))


class IncidentApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)
        cls.headers = _auth_headers()
        cls.prefix = f"T{uuid.uuid4().hex[:8].upper()}"
        cls.created_ids: list[int] = []

    @classmethod
    def tearDownClass(cls) -> None:
        with session_scope() as session:
            repository = IncidentRepository(session)
            for incident_id in cls.created_ids:
                repository.delete(incident_id)

    def _post(self, path: str, body: dict):
        return self.client.post(f"/incident{path}", json=body, headers=self.headers)

    def _add(self, suffix: str, **extra) -> dict:
        payload = {"title": f"{self.prefix} Test incident {suffix}", **extra}
        response = self._post("/add", payload)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()["data"]
        self.created_ids.append(data["id"])
        return data

    def test_crud_cycle(self) -> None:
        created = self._add("A1", severity="CRITICAL", environment="PRODUCTION")
        self.assertIsInstance(created["id"], int)
        self.assertEqual(created["status"], "OPEN")
        code_year, _ = _extract_sequence(created["code"])
        self.assertEqual(code_year, datetime.now(timezone.utc).year)

        detail = self.client.get(
            "/incident/get-one", params={"id": created["id"]}, headers=self.headers
        )
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["data"]["code"], created["code"])

        update = self.client.put(
            "/incident/update",
            json={"id": created["id"], "status": "RESOLVED", "assigneeName": None},
            headers=self.headers,
        )
        self.assertEqual(update.status_code, 200, update.text)
        self.assertEqual(update.json()["data"]["status"], "RESOLVED")
        self.assertEqual(update.json()["data"]["code"], created["code"])

        listing = self._post(
            "/get-all",
            {"search": created["code"], "orderBy": "code", "page": 1, "size": 1},
        )
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["metaData"]["pagination"]["totalElements"], 1)

        deleted = self.client.delete(
            "/incident/delete", params={"id": created["id"]}, headers=self.headers
        )
        self.assertEqual(deleted.status_code, 200)
        missing = self.client.get(
            "/incident/get-one", params={"id": created["id"]}, headers=self.headers
        )
        self.assertEqual(missing.status_code, 400)

    def test_auto_generate_sequential_codes(self) -> None:
        first = self._add("SEQ1")
        second = self._add("SEQ2")
        first_year, first_sequence = _extract_sequence(first["code"])
        second_year, second_sequence = _extract_sequence(second["code"])
        self.assertEqual(first_year, second_year)
        self.assertEqual(second_sequence, first_sequence + 1)

    def test_create_ignores_client_supplied_code(self) -> None:
        created = self._add("FAKE", code="FAKE-999")
        self.assertNotEqual(created["code"], "FAKE-999")
        _extract_sequence(created["code"])

    def test_update_keeps_code_immutable(self) -> None:
        created = self._add("IMMUTABLE")
        response = self.client.put(
            "/incident/update",
            json={"id": created["id"], "code": "HACK-001", "status": "INVESTIGATING"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        updated = response.json()["data"]
        self.assertEqual(updated["status"], "INVESTIGATING")
        self.assertEqual(updated["code"], created["code"])

    def test_concurrent_creation_generates_unique_sequential_codes(self) -> None:
        worker_count = 6

        def create_worker(index: int) -> tuple[int, dict]:
            with TestClient(app) as worker_client:
                response = worker_client.post(
                    "/incident/add",
                    json={"title": f"{self.prefix} Concurrent incident {index}"},
                    headers=self.headers,
                )
                return response.status_code, response.json()

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            results = list(executor.map(create_worker, range(worker_count)))

        sequences: list[int] = []
        codes: list[str] = []
        for status_code, body in results:
            self.assertEqual(status_code, 200, body)
            data = body["data"]
            self.created_ids.append(data["id"])
            codes.append(data["code"])
            _, sequence = _extract_sequence(data["code"])
            sequences.append(sequence)

        self.assertEqual(len(set(codes)), worker_count)
        sorted_sequences = sorted(sequences)
        self.assertEqual(
            sorted_sequences,
            list(range(sorted_sequences[0], sorted_sequences[0] + worker_count)),
        )

    def test_validation_returns_422(self) -> None:
        base = {"title": f"{self.prefix} Validation"}
        self.assertEqual(self._post("/add", {**base, "severity": "EXTREME"}).status_code, 422)
        self.assertEqual(self._post("/add", {**base, "unknown": 1}).status_code, 422)
        self.assertEqual(self._post("/get-all", {"orderBy": "password"}).status_code, 422)

    def test_page_beyond_last_returns_empty(self) -> None:
        response = self._post("/get-all", {"page": 999, "size": 10})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], [])


if __name__ == "__main__":
    unittest.main()
