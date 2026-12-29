"""Pydantic request and response contracts for the incidents API."""
from datetime import datetime, timezone
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from models.incident import (
    INCIDENT_ENVIRONMENTS,
    INCIDENT_SEVERITIES,
    INCIDENT_STATUSES,
)
from schemas import FindDTO

IncidentSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
IncidentStatus = Literal["OPEN", "INVESTIGATING", "RESOLVED", "CLOSED"]
IncidentEnvironment = Literal["PRODUCTION", "STAGING", "DEVELOPMENT"]
IncidentOrderDirection = Literal["asc", "desc"]
IncidentSearchOperator = Literal["and", "or"]

if get_args(IncidentSeverity) != INCIDENT_SEVERITIES:
    raise RuntimeError("IncidentSeverity literal out of sync with model constants")
if get_args(IncidentStatus) != INCIDENT_STATUSES:
    raise RuntimeError("IncidentStatus literal out of sync with model constants")
if get_args(IncidentEnvironment) != INCIDENT_ENVIRONMENTS:
    raise RuntimeError("IncidentEnvironment literal out of sync with model constants")

INCIDENT_CODE_PATTERN = r"^[A-Z0-9-]+$"

ALLOWED_INCIDENT_FIELDS: tuple[str, ...] = (
    "id",
    "code",
    "title",
    "severity",
    "status",
    "assigneeName",
    "affectedService",
    "environment",
    "dueAt",
    "createdAt",
    "updatedAt",
)
ALLOWED_INCIDENT_FIELD_SET: frozenset[str] = frozenset(ALLOWED_INCIDENT_FIELDS)
DEFAULT_INCIDENT_SEARCH_FIELDS: tuple[str, ...] = (
    "code",
    "title",
    "assigneeName",
    "affectedService",
)
NON_NULLABLE_UPDATE_FIELDS: tuple[str, ...] = ("code", "title", "severity", "status")


def _strip_required_text(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    return value


def _strip_optional_text(value: Any) -> Any:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned if cleaned else None
    return value


def _ensure_utc_timezone(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class IncidentCreateDTO(BaseModel):
    """Request payload for creating an incident."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=3, max_length=32, pattern=INCIDENT_CODE_PATTERN)
    title: str = Field(..., min_length=3, max_length=200)
    description: str | None = Field(default=None)
    severity: IncidentSeverity = Field(default="MEDIUM")
    status: IncidentStatus = Field(default="OPEN")
    assigneeName: str | None = Field(default=None, max_length=100)
    dueAt: datetime | None = Field(default=None)
    sourceSystem: str | None = Field(default=None, max_length=100)
    affectedService: str | None = Field(default=None, max_length=100)
    environment: IncidentEnvironment | None = Field(default=None)
    externalReference: str | None = Field(default=None, max_length=128)
    resolutionNotes: str | None = Field(default=None)

    @field_validator("code", "title", mode="before")
    @classmethod
    def normalize_required_text(cls, value: Any) -> Any:
        """Trim outer whitespace on required text fields before length validation."""
        return _strip_required_text(value)

    @field_validator(
        "description",
        "assigneeName",
        "sourceSystem",
        "affectedService",
        "externalReference",
        "resolutionNotes",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value: Any) -> Any:
        """Trim optional text fields and collapse blank strings to None."""
        return _strip_optional_text(value)

    @field_validator("dueAt", mode="after")
    @classmethod
    def normalize_due_at(cls, value: datetime | None) -> datetime | None:
        """Attach UTC timezone when a naive datetime is submitted."""
        return _ensure_utc_timezone(value)


class IncidentUpdateDTO(BaseModel):
    """Request payload for updating an existing incident by integer id."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(..., gt=0)
    code: str | None = Field(
        default=None, min_length=3, max_length=32, pattern=INCIDENT_CODE_PATTERN
    )
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None)
    severity: IncidentSeverity | None = Field(default=None)
    status: IncidentStatus | None = Field(default=None)
    assigneeName: str | None = Field(default=None, max_length=100)
    dueAt: datetime | None = Field(default=None)
    sourceSystem: str | None = Field(default=None, max_length=100)
    affectedService: str | None = Field(default=None, max_length=100)
    environment: IncidentEnvironment | None = Field(default=None)
    externalReference: str | None = Field(default=None, max_length=128)
    resolutionNotes: str | None = Field(default=None)

    @field_validator("code", "title", mode="before")
    @classmethod
    def normalize_required_text(cls, value: Any) -> Any:
        """Trim outer whitespace on non-null code and title updates."""
        return _strip_required_text(value)

    @field_validator(
        "description",
        "assigneeName",
        "sourceSystem",
        "affectedService",
        "externalReference",
        "resolutionNotes",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value: Any) -> Any:
        """Trim optional text fields and collapse blank strings to None."""
        return _strip_optional_text(value)

    @field_validator("dueAt", mode="after")
    @classmethod
    def normalize_due_at(cls, value: datetime | None) -> datetime | None:
        """Attach UTC timezone when a naive datetime is submitted."""
        return _ensure_utc_timezone(value)

    @model_validator(mode="after")
    def reject_explicit_null_required_fields(self) -> "IncidentUpdateDTO":
        """Reject explicit null values for non-nullable incident columns."""
        for field_name in NON_NULLABLE_UPDATE_FIELDS:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class IncidentFindDTO(FindDTO):
    """Paginated search, sort, and filter request payload for incidents."""

    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(default=None, max_length=200)
    search_by: list[str] = Field(default_factory=list)
    operator: IncidentSearchOperator | None = Field(default=None)
    orderBy: str = Field(default="createdAt")
    order: IncidentOrderDirection = Field(default="desc")
    page: int = Field(default=1, ge=1)
    size: int = Field(default=10, ge=1, le=100)
    searchIgnoreSpecial: bool = Field(default=False)
    filters: list[dict[str, Any]] = Field(default_factory=list)
    severity: IncidentSeverity | None = Field(default=None)
    status: IncidentStatus | None = Field(default=None)
    environment: IncidentEnvironment | None = Field(default=None)
    affectedService: str | None = Field(default=None, max_length=100)

    @field_validator("order", mode="before")
    @classmethod
    def normalize_order(cls, value: Any) -> Any:
        """Normalize sort direction strings to lowercase."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("operator", mode="before")
    @classmethod
    def normalize_operator(cls, value: Any) -> Any:
        """Normalize boolean search operator strings to lowercase."""
        if isinstance(value, str):
            cleaned = value.strip().lower()
            return cleaned if cleaned else None
        return value

    @field_validator("affectedService", mode="before")
    @classmethod
    def normalize_affected_service(cls, value: Any) -> Any:
        """Trim affectedService filter and collapse blank strings to None."""
        return _strip_optional_text(value)

    @field_validator("orderBy", mode="after")
    @classmethod
    def validate_order_by(cls, value: str) -> str:
        """Restrict orderBy to the allowlisted incident fields."""
        if value not in ALLOWED_INCIDENT_FIELD_SET:
            raise ValueError(f"Unsupported orderBy field: {value}")
        return value

    @field_validator("search_by", mode="after")
    @classmethod
    def validate_search_by(cls, values: list[str]) -> list[str]:
        """Restrict search_by entries to the allowlisted incident fields."""
        for field_name in values:
            if field_name not in ALLOWED_INCIDENT_FIELD_SET:
                raise ValueError(f"Unsupported search_by field: {field_name}")
        return values


class IncidentResponseDTO(BaseModel):
    """Public camelCase representation of an incident record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: str
    description: str | None
    severity: IncidentSeverity
    status: IncidentStatus
    assigneeName: str | None
    dueAt: datetime | None
    sourceSystem: str | None
    affectedService: str | None
    environment: IncidentEnvironment | None
    externalReference: str | None
    resolutionNotes: str | None
    createdAt: datetime
    updatedAt: datetime
