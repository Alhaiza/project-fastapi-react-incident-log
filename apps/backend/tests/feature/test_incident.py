"""Regression tests for the /incident CRUD API.

Run from apps/backend: ``python -m unittest discover -s tests -t . -v`` (pytest also works).
"""
import sys
import unittest
import uuid

sys.argv = [sys.argv[0]]

from fastapi.testclient import TestClient  # noqa: E402

from api import app, settings  # noqa: E402
from auth.auth_handler import sign_jwt  # noqa: E402
from repositories.incident import IncidentRepository  # noqa: E402
from util.database import session_scope  # noqa: E402


def _auth_headers() -> dict:
    if settings.JWT_ACTIVE:
        return {"Authorization": f"Bearer {sign_jwt('test-user', None, True)['token']}"}
    return {}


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
        payload = {"code": f"{self.prefix}-{suffix}", "title": f"Test incident {suffix}", **extra}
        response = self._post("/add", payload)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()["data"]
        self.created_ids.append(data["id"])
        return data

    def test_crud_cycle(self) -> None:
        created = self._add("A1", severity="CRITICAL", environment="PRODUCTION")
        self.assertIsInstance(created["id"], int)
        self.assertEqual(created["status"], "OPEN")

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

        listing = self._post(
            "/get-all", {"search": self.prefix, "orderBy": "code", "page": 1, "size": 1}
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

    def test_duplicate_code_returns_400(self) -> None:
        created = self._add("B1")
        response = self._post("/add", {"code": created["code"], "title": "Duplicate"})
        self.assertEqual(response.status_code, 400)
        message = response.json()["detail"]["metaData"]["message"]
        self.assertEqual(message, "Incident code already exists")

    def test_validation_returns_422(self) -> None:
        base = {"code": f"{self.prefix}-C1", "title": "Validation"}
        self.assertEqual(self._post("/add", {**base, "severity": "EXTREME"}).status_code, 422)
        self.assertEqual(self._post("/add", {**base, "unknown": 1}).status_code, 422)
        self.assertEqual(self._post("/get-all", {"orderBy": "password"}).status_code, 422)

    def test_page_beyond_last_returns_empty(self) -> None:
        response = self._post("/get-all", {"page": 999, "size": 10})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], [])


if __name__ == "__main__":
    unittest.main()
