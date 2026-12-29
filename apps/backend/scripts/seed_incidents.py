"""Idempotent CLI seeder for local development data in the ``incidents`` table."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from typing import Any

from dotenv import load_dotenv
from loguru import logger

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

ENV_FILE = BACKEND_ROOT / ".env"
load_dotenv(ENV_FILE, override=True)

from config.base import Setting  # noqa: E402

Setting(file=str(ENV_FILE))

from repositories.incident import IncidentRepository  # noqa: E402
from schemas.incident import IncidentCreateDTO  # noqa: E402
from service.incident import add_incident  # noqa: E402
from util.database import session_scope  # noqa: E402


def _offset_utc(reference_time: datetime, hours: int) -> datetime:
    return reference_time + timedelta(hours=hours)


def build_seed_payloads(reference_time: datetime) -> list[dict[str, Any]]:
    """Build 15 deterministic synthetic incident payloads covering all UI and API states."""
    return [
        {
            "code": "INC-2026-001",
            "title": "Token verification latency spike on edge gateway",
            "description": "Elevated p99 signature validation latency affecting login bursts.",
            "severity": "CRITICAL",
            "status": "OPEN",
            "assigneeName": "Alya Pratama",
            "dueAt": _offset_utc(reference_time, -36),
            "sourceSystem": "Prometheus Alertmanager",
            "affectedService": "auth-gateway",
            "environment": "PRODUCTION",
            "externalReference": "OPS-401",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-002",
            "title": "Checkout settlement callback timeout",
            "description": "Upstream clearing webhook retries exceeded five consecutive attempts.",
            "severity": "CRITICAL",
            "status": "INVESTIGATING",
            "assigneeName": "Bima Santoso",
            "dueAt": _offset_utc(reference_time, -18),
            "sourceSystem": "Datadog APM",
            "affectedService": "payment-api",
            "environment": "PRODUCTION",
            "externalReference": "OPS-402",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-003",
            "title": "JWKS key rotation cache staleness",
            "description": "Edge verification nodes served expired signing keys for six minutes.",
            "severity": "CRITICAL",
            "status": "RESOLVED",
            "assigneeName": "SRE On-Call",
            "dueAt": _offset_utc(reference_time, 24),
            "sourceSystem": "PagerDuty",
            "affectedService": "auth-gateway",
            "environment": "PRODUCTION",
            "externalReference": "OPS-403",
            "resolutionNotes": "Flushed JWKS cache and shortened refresh TTL to 60 seconds.",
        },
        {
            "code": "INC-2026-004",
            "title": "Duplicate idempotency key rejection on ledger write",
            "description": "Retry worker re-sent batch payloads after transient connection reset.",
            "severity": "HIGH",
            "status": "OPEN",
            "assigneeName": "Nadia Kusuma",
            "dueAt": _offset_utc(reference_time, -6),
            "sourceSystem": "Sentry",
            "affectedService": "payment-api",
            "environment": "PRODUCTION",
            "externalReference": "OPS-404",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-005",
            "title": "Consumer lag exceeding threshold on telemetry partition",
            "description": "Ingest worker backlog crossed 50k messages during peak sensor flush.",
            "severity": "HIGH",
            "status": "INVESTIGATING",
            "assigneeName": "Raka Mahendra",
            "dueAt": _offset_utc(reference_time, -2),
            "sourceSystem": "Grafana Alerts",
            "affectedService": "telemetry-ingest",
            "environment": "PRODUCTION",
            "externalReference": "OPS-405",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-006",
            "title": "Asset manifest mismatch after staging deployment",
            "description": "Stale chunk references returned 404 for newly loaded filter modules.",
            "severity": "HIGH",
            "status": "RESOLVED",
            "assigneeName": "Dimas Wijaya",
            "dueAt": _offset_utc(reference_time, 12),
            "sourceSystem": "GitHub Actions",
            "affectedService": "web-portal",
            "environment": "STAGING",
            "externalReference": "OPS-406",
            "resolutionNotes": "Rebuilt asset manifest and invalidated staging CDN edge cache.",
        },
        {
            "code": "INC-2026-007",
            "title": "Elevated 403 rate on service token refresh",
            "description": "Clock skew across secondary cluster triggered premature token expiry.",
            "severity": "HIGH",
            "status": "CLOSED",
            "assigneeName": "SOC Lead",
            "dueAt": _offset_utc(reference_time, 48),
            "sourceSystem": "CloudWatch",
            "affectedService": "auth-gateway",
            "environment": "PRODUCTION",
            "externalReference": "OPS-407",
            "resolutionNotes": "Restored NTP sync across cluster nodes and verified 0 errors.",
        },
        {
            "code": "INC-2026-008",
            "title": "Schema drift warning on staging telemetry metrics",
            "description": "Optional diagnostic tag emitted numeric values instead of strings.",
            "severity": "MEDIUM",
            "status": "OPEN",
            "assigneeName": None,
            "dueAt": _offset_utc(reference_time, 16),
            "sourceSystem": "Prometheus Alertmanager",
            "affectedService": "telemetry-ingest",
            "environment": "STAGING",
            "externalReference": None,
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-009",
            "title": "Pagination state reset on filter toggle in dev preview",
            "description": None,
            "severity": "MEDIUM",
            "status": "OPEN",
            "assigneeName": "Sari Wulandari",
            "dueAt": None,
            "sourceSystem": None,
            "affectedService": "web-portal",
            "environment": "DEVELOPMENT",
            "externalReference": "OPS-409",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-010",
            "title": "Slow settlement reconciliation query on staging replica",
            "description": "Sequential scan observed on weekly settlement summary batch job.",
            "severity": "MEDIUM",
            "status": "INVESTIGATING",
            "assigneeName": "Fajar Nugroho",
            "dueAt": _offset_utc(reference_time, 36),
            "sourceSystem": "Datadog APM",
            "affectedService": "payment-api",
            "environment": "STAGING",
            "externalReference": "OPS-410",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-011",
            "title": "Dead-letter queue archival delay in dev pipeline",
            "description": "Archival cron skipped one batch due to locked temporary marker.",
            "severity": "MEDIUM",
            "status": "RESOLVED",
            "assigneeName": "Platform On-Call",
            "dueAt": _offset_utc(reference_time, 72),
            "sourceSystem": "Sentry",
            "affectedService": "telemetry-ingest",
            "environment": "DEVELOPMENT",
            "externalReference": None,
            "resolutionNotes": "Cleared stale lock marker and reprocessed queued batch.",
        },
        {
            "code": "INC-2026-012",
            "title": "Cross-environment alert routing rule audit",
            "description": "Routine verification of escalation channels for unassigned alerts.",
            "severity": "MEDIUM",
            "status": "CLOSED",
            "assigneeName": "Alya Pratama",
            "dueAt": _offset_utc(reference_time, 96),
            "sourceSystem": None,
            "affectedService": None,
            "environment": None,
            "externalReference": "OPS-412",
            "resolutionNotes": "Confirmed routing matrix and archived audit checklist.",
        },
        {
            "code": "INC-2026-013",
            "title": "Unclassified operational log triage placeholder",
            "description": None,
            "severity": "LOW",
            "status": "OPEN",
            "assigneeName": None,
            "dueAt": None,
            "sourceSystem": None,
            "affectedService": None,
            "environment": None,
            "externalReference": None,
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-014",
            "title": "Minor table column alignment shift on narrow viewport",
            "description": "Long service labels wrap onto two lines below 1024px breakpoint.",
            "severity": "LOW",
            "status": "INVESTIGATING",
            "assigneeName": "Bima Santoso",
            "dueAt": _offset_utc(reference_time, 60),
            "sourceSystem": "Grafana Alerts",
            "affectedService": "web-portal",
            "environment": "STAGING",
            "externalReference": "OPS-414",
            "resolutionNotes": None,
        },
        {
            "code": "INC-2026-015",
            "title": "Deprecated health probe header cleanup in dev gateway",
            "description": None,
            "severity": "LOW",
            "status": "CLOSED",
            "assigneeName": None,
            "dueAt": None,
            "sourceSystem": "GitHub Actions",
            "affectedService": "auth-gateway",
            "environment": "DEVELOPMENT",
            "externalReference": None,
            "resolutionNotes": "Removed deprecated probe header from development gateway config.",
        },
    ]


def seed_incidents() -> tuple[int, int]:
    """Insert missing deterministic seed incidents through Pydantic and service validation."""
    reference_time = datetime.now(timezone.utc).replace(microsecond=0)
    payloads = build_seed_payloads(reference_time)
    inserted_count = 0
    skipped_count = 0

    for payload in payloads:
        incident_input = IncidentCreateDTO(**payload)
        with session_scope() as session:
            already_exists = IncidentRepository(session).exists_by_code(incident_input.code)
        if already_exists:
            skipped_count += 1
            logger.info("Skipped existing seed incident {}", incident_input.code)
            continue

        add_incident(incident_input)
        inserted_count += 1
        logger.info("Inserted seed incident {}", incident_input.code)

    logger.info(
        "Seed complete: inserted={} skipped={} total_seed_records={}",
        inserted_count,
        skipped_count,
        len(payloads),
    )
    return inserted_count, skipped_count


def cleanup_incidents() -> tuple[int, int]:
    """Delete only deterministic seed incidents by code without touching other records."""
    reference_time = datetime.now(timezone.utc).replace(microsecond=0)
    seed_codes = [payload["code"] for payload in build_seed_payloads(reference_time)]
    deleted_count = 0
    missing_count = 0

    with session_scope() as session:
        repository = IncidentRepository(session)
        for incident_code in seed_codes:
            existing_record = repository.find_one(code=incident_code)
            if not existing_record:
                missing_count += 1
                continue
            repository.delete(existing_record["id"])
            deleted_count += 1
            logger.info("Deleted seed incident {}", incident_code)

    logger.info(
        "Cleanup complete: deleted={} missing={} total_seed_records={}",
        deleted_count,
        missing_count,
        len(seed_codes),
    )
    return deleted_count, missing_count


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI options for incident seeding and deterministic cleanup."""
    parser = argparse.ArgumentParser(
        description="Seed or clean up deterministic local development incidents."
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Delete only the 15 deterministic seed incidents by code.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Run the incident seeder CLI."""
    arguments = parse_arguments(argv)
    if arguments.cleanup:
        cleanup_incidents()
    else:
        seed_incidents()


if __name__ == "__main__":
    main()
