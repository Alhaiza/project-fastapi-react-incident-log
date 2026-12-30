"""Repository for the ``incidents`` table using ``bigint`` identity primary keys."""
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import String, and_, cast, or_, select, text
from sqlalchemy import delete as sqlalchemy_delete
from sqlalchemy import update as sqlalchemy_update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.sql.elements import ColumnElement

from models.base import utcnow
from models.incident import Incident as IncidentModel
from repositories.base import BaseSQLRepository
from util.case import snake_to_camel
from util.sql_query_builder import build_filter_conditions

NON_TEXT_SEARCH_FIELDS: frozenset[str] = frozenset(
    {"id", "dueAt", "createdAt", "updatedAt"}
)
INCIDENT_CODE_LOCK_NAMESPACE = 7271002
INCIDENT_CODE_PREFIX = "INC"


def _coerce_integer_id(identifier: Any) -> int:
    if isinstance(identifier, bool):
        raise ValueError("Incident id must be an integer, not boolean")
    parsed_id = int(identifier)
    if parsed_id <= 0:
        raise ValueError("Incident id must be a positive integer")
    return parsed_id


def _escape_like_pattern(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class IncidentRepository(BaseSQLRepository):
    """Data-access layer for ``incidents`` with integer primary key handling."""

    model = IncidentModel

    def _coerce_value(self, field: str, value: Any) -> Any:
        if field == "id":
            return _coerce_integer_id(value)
        return value

    def _row_to_dict(self, row: IncidentModel | None) -> dict[str, Any]:
        if row is None:
            return {}
        serialized: dict[str, Any] = {}
        for column in row.__table__.columns:
            value = getattr(row, column.name)
            if isinstance(value, datetime):
                value = value.astimezone(timezone.utc).isoformat()
            serialized[snake_to_camel(column.name)] = value
        return serialized

    def get_by_id(self, incident_id: int) -> dict[str, Any]:
        """Fetch a single incident by its integer primary key."""
        row = self.session.get(self.model, _coerce_integer_id(incident_id))
        return self._row_to_dict(row)

    def exists_by_code(
        self, code: str, exclude_id: int | None = None
    ) -> bool:
        """Check whether an incident with the given unique code already exists."""
        statement = select(self.model.id).where(self.model.code == code)
        if exclude_id is not None:
            statement = statement.where(
                self.model.id != _coerce_integer_id(exclude_id)
            )
        return (
            self.session.execute(statement.limit(1)).scalar_one_or_none()
            is not None
        )

    def generate_next_code(self, year: int) -> str:
        """Generate the next sequential INC-<YYYY>-<SEQ> code under a transaction advisory lock."""
        self.session.execute(
            text("SELECT pg_advisory_xact_lock(:namespace, :year)"),
            {"namespace": INCIDENT_CODE_LOCK_NAMESPACE, "year": year},
        )
        match_pattern = f"^{INCIDENT_CODE_PREFIX}-{year}-[0-9]+$"
        extract_pattern = f"^{INCIDENT_CODE_PREFIX}-{year}-([0-9]+)$"
        last_sequence = self.session.execute(
            text(
                "SELECT COALESCE("
                "MAX(CAST(substring(code FROM :extract_pattern) AS BIGINT)), 0"
                ") FROM incidents WHERE code ~ :match_pattern"
            ),
            {"extract_pattern": extract_pattern, "match_pattern": match_pattern},
        ).scalar_one()
        next_sequence = int(last_sequence) + 1
        return f"{INCIDENT_CODE_PREFIX}-{year}-{next_sequence:03d}"

    def update(
        self, incident_id: int, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Partially update an incident by integer id and return the updated record."""
        target_id = _coerce_integer_id(incident_id)
        payload = self._snake_dict(data)
        if not payload:
            return self.get_by_id(target_id)
        payload["updated_at"] = utcnow()
        statement = (
            sqlalchemy_update(self.model)
            .where(self.model.id == target_id)
            .values(**payload)
        )
        self.session.execute(statement)
        self.session.flush()
        return self.get_by_id(target_id)

    def upsert(
        self, incident_id: int, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Insert or update an incident by explicit integer id."""
        target_id = _coerce_integer_id(incident_id)
        payload = self._snake_dict(data)
        current_time = utcnow()
        payload["id"] = target_id
        payload["created_at"] = current_time
        payload["updated_at"] = current_time
        statement = postgresql_insert(self.model).values(**payload)
        update_columns = {
            column_name: statement.excluded[column_name]
            for column_name in payload
            if column_name not in ("id", "created_at")
        }
        statement = statement.on_conflict_do_update(
            index_elements=["id"], set_=update_columns
        )
        self.session.execute(statement)
        self.session.flush()
        return self.get_by_id(target_id)

    def delete(self, incident_id: int) -> bool:
        """Delete an incident by integer id and return True if a row was removed."""
        statement = sqlalchemy_delete(self.model).where(
            self.model.id == _coerce_integer_id(incident_id)
        )
        result = self.session.execute(statement)
        self.session.flush()
        return (result.rowcount or 0) > 0

    def build_incident_conditions(
        self,
        *,
        search: str | None = None,
        search_fields: tuple[str, ...] = (),
        operator: str | None = None,
        severity: str | None = None,
        status: str | None = None,
        environment: str | None = None,
        affected_service: str | None = None,
        filters: list[dict[str, Any]] | None = None,
    ) -> list[ColumnElement[bool]]:
        """Build parameterized SQLAlchemy filter expressions for incident queries."""
        conditions: list[ColumnElement[bool]] = []

        if severity is not None:
            conditions.append(self.model.severity == severity)
        if status is not None:
            conditions.append(self.model.status == status)
        if environment is not None:
            conditions.append(self.model.environment == environment)
        if affected_service is not None:
            escaped_service = _escape_like_pattern(affected_service)
            conditions.append(
                self.model.affected_service.ilike(
                    f"%{escaped_service}%", escape="\\"
                )
            )

        cleaned_search = search.strip() if search else ""
        if cleaned_search and search_fields:
            search_condition = self._build_search_condition(
                cleaned_search, search_fields, operator
            )
            if search_condition is not None:
                conditions.append(search_condition)

        if filters:
            conditions.extend(
                build_filter_conditions(
                    self.model,
                    filters,
                    date_fields=["dueAt", "createdAt", "updatedAt"],
                )
            )

        return conditions

    def _build_search_condition(
        self,
        search: str,
        search_fields: tuple[str, ...],
        operator: str | None,
    ) -> ColumnElement[bool] | None:
        terms = [term for term in search.split() if term] if operator else [search]
        if not terms:
            return None

        field_expressions: list[ColumnElement[bool]] = []
        for field_name in search_fields:
            column = self._col(field_name)
            searchable_column = (
                cast(column, String)
                if field_name in NON_TEXT_SEARCH_FIELDS
                else column
            )
            term_expressions = [
                searchable_column.ilike(
                    f"%{_escape_like_pattern(term)}%", escape="\\"
                )
                for term in terms
            ]
            if operator == "and":
                field_expressions.append(and_(*term_expressions))
            else:
                field_expressions.append(or_(*term_expressions))

        return or_(*field_expressions) if field_expressions else None
