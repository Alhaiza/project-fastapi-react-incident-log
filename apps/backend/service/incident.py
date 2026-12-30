"""Business logic for the Tactical Incident & Operations Log service."""
from datetime import datetime, timezone
from time import time
from typing import Any, NoReturn

from fastapi import HTTPException
from loguru import logger
from sqlalchemy.exc import IntegrityError

from repositories.incident import IncidentRepository
from schemas.base_response import BaseResponse, BaseResponseFailed
from schemas.incident import (
    ALLOWED_INCIDENT_FIELD_SET,
    DEFAULT_INCIDENT_SEARCH_FIELDS,
    IncidentCreateDTO,
    IncidentFindDTO,
    IncidentUpdateDTO,
)
from schemas.metadata import MetadataFailed, MetadataSuccess
from schemas.pagination import Pagination
from util.database import session_scope
from util.helper import get_execution_time

MAX_CODE_GENERATION_RETRIES = 3


def _raise_bad_request(message: str, start_time: float) -> NoReturn:
    detail = BaseResponseFailed(
        metaData=MetadataFailed(
            executionTime=get_execution_time(start_time),
            responseCode=400,
            message=message,
        )
    ).model_dump()
    raise HTTPException(status_code=400, detail=detail)


def _map_integrity_error(error: IntegrityError) -> str:
    raw_message = str(error.orig) if error.orig is not None else ""
    if "ix_incidents_code" in raw_message:
        return "Incident code already exists"
    if "ck_incidents_severity" in raw_message:
        return "Invalid incident severity"
    if "ck_incidents_status" in raw_message:
        return "Invalid incident status"
    if "ck_incidents_environment" in raw_message:
        return "Invalid incident environment"
    return "Incident violates data integrity constraints"


def _validate_positive_id(incident_id: int, start_time: float) -> int:
    if isinstance(incident_id, bool) or incident_id <= 0:
        _raise_bad_request("Incident id must be a positive integer", start_time)
    return incident_id


def _sanitize_filters(
    raw_filters: list[dict[str, Any]], start_time: float
) -> list[dict[str, Any]]:
    sanitized: list[dict[str, Any]] = []
    for filter_item in raw_filters:
        if not isinstance(filter_item, dict):
            _raise_bad_request("Each filter entry must be an object", start_time)
        field_name = filter_item.get("field")
        if field_name is not None and field_name not in ALLOWED_INCIDENT_FIELD_SET:
            _raise_bad_request(
                f"Unsupported filter field: {field_name}", start_time
            )
        sanitized.append(filter_item)
    return sanitized


def add_incident(dto: IncidentCreateDTO) -> BaseResponse:
    """Create a new incident with a server-generated sequential incident code."""
    start_time = time()
    created_record: dict[str, Any] = {}

    for attempt in range(MAX_CODE_GENERATION_RETRIES):
        try:
            with session_scope() as session:
                repository = IncidentRepository(session)
                payload = dto.model_dump()
                current_year = datetime.now(timezone.utc).year
                payload["code"] = repository.generate_next_code(current_year)
                created_record = repository.create(payload)
            break
        except HTTPException:
            raise
        except IntegrityError as error:
            raw_message = str(error.orig) if error.orig is not None else ""
            if (
                "ix_incidents_code" in raw_message
                and attempt < MAX_CODE_GENERATION_RETRIES - 1
            ):
                logger.warning(
                    "Incident code collision on attempt {}, retrying", attempt + 1
                )
                continue
            logger.warning("Incident creation integrity violation: {}", error.orig)
            _raise_bad_request(_map_integrity_error(error), start_time)

    return BaseResponse(
        data=created_record,
        metaData=MetadataSuccess(executionTime=get_execution_time(start_time)),
    )


def get_all_incidents(dto: IncidentFindDTO) -> BaseResponse:
    """Return paginated, filtered, and sorted incidents using allowlisted fields."""
    start_time = time()
    if dto.orderBy not in ALLOWED_INCIDENT_FIELD_SET:
        _raise_bad_request(f"Unsupported orderBy field: {dto.orderBy}", start_time)

    for field_name in dto.search_by:
        if field_name not in ALLOWED_INCIDENT_FIELD_SET:
            _raise_bad_request(
                f"Unsupported search_by field: {field_name}", start_time
            )

    sanitized_filters = _sanitize_filters(dto.filters, start_time)
    search_fields = (
        tuple(dto.search_by) if dto.search_by else DEFAULT_INCIDENT_SEARCH_FIELDS
    )
    offset = (dto.page - 1) * dto.size

    with session_scope() as session:
        repository = IncidentRepository(session)
        conditions = repository.build_incident_conditions(
            search=dto.search,
            search_fields=search_fields,
            operator=dto.operator,
            severity=dto.severity,
            status=dto.status,
            environment=dto.environment,
            affected_service=dto.affectedService,
            filters=sanitized_filters,
        )
        items = repository.find(
            where=conditions,
            skip=offset,
            limit=dto.size,
            order_by=dto.orderBy,
            order=dto.order,
        )
        total_elements = repository.count(where=conditions)

    pagination = Pagination.count_total_pages(dto.size, total_elements)
    return BaseResponse(
        data=items,
        metaData=MetadataSuccess(
            pagination=pagination,
            executionTime=get_execution_time(start_time),
        ),
    )


def get_one_incident(incident_id: int) -> BaseResponse:
    """Fetch a single incident by its integer primary key."""
    start_time = time()
    target_id = _validate_positive_id(incident_id, start_time)

    with session_scope() as session:
        repository = IncidentRepository(session)
        record = repository.get_by_id(target_id)
        if not record:
            _raise_bad_request("Incident not found", start_time)

    return BaseResponse(
        data=record,
        metaData=MetadataSuccess(executionTime=get_execution_time(start_time)),
    )


def update_incident(dto: IncidentUpdateDTO) -> BaseResponse:
    """Update an existing incident by integer id while keeping its code immutable."""
    start_time = time()
    updates = dto.model_dump(exclude_unset=True)
    updates.pop("id", None)
    updates.pop("code", None)

    try:
        with session_scope() as session:
            repository = IncidentRepository(session)
            existing_record = repository.get_by_id(dto.id)
            if not existing_record:
                _raise_bad_request("Incident not found", start_time)
            updated_record = repository.update(dto.id, updates)
    except HTTPException:
        raise
    except IntegrityError as error:
        logger.warning("Incident update integrity violation: {}", error.orig)
        _raise_bad_request(_map_integrity_error(error), start_time)

    return BaseResponse(
        data=updated_record,
        metaData=MetadataSuccess(executionTime=get_execution_time(start_time)),
    )


def delete_incident(incident_id: int) -> BaseResponse:
    """Delete an incident by its integer primary key."""
    start_time = time()
    target_id = _validate_positive_id(incident_id, start_time)

    with session_scope() as session:
        repository = IncidentRepository(session)
        deleted = repository.delete(target_id)
        if not deleted:
            _raise_bad_request("Incident not found", start_time)

    return BaseResponse(
        data={"id": target_id, "deleted": True},
        metaData=MetadataSuccess(executionTime=get_execution_time(start_time)),
    )
