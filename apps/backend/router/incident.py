"""HTTP routes for the Tactical Incident & Operations Log resource."""
from fastapi import APIRouter, Query

from schemas.base_response import BaseResponse
from schemas.incident import (
    IncidentCreateDTO,
    IncidentFindDTO,
    IncidentUpdateDTO,
)
from service.incident import (
    add_incident,
    delete_incident,
    get_all_incidents,
    get_one_incident,
    update_incident,
)
from util.helper import is_include_schema, router_param_builder

RESOURCE_TAG = "incident"
_router_parameters = router_param_builder(RESOURCE_TAG)
_router_parameters["tags"] = ["Incident"]
router = APIRouter(**_router_parameters)


@router.post(
    "/add",
    response_model=BaseResponse,
    summary="Create a new incident",
    include_in_schema=is_include_schema(RESOURCE_TAG, "add"),
)
def add(dto: IncidentCreateDTO) -> BaseResponse:
    return add_incident(dto)


@router.post(
    "/get-all",
    response_model=BaseResponse,
    summary="List incidents with pagination, search, filters, and sorting",
    include_in_schema=is_include_schema(RESOURCE_TAG, "get-all"),
)
def get_all(dto: IncidentFindDTO) -> BaseResponse:
    return get_all_incidents(dto)


@router.get(
    "/get-one",
    response_model=BaseResponse,
    summary="Fetch a single incident by integer id",
    include_in_schema=is_include_schema(RESOURCE_TAG, "get-one"),
)
def get_one(id: int = Query(..., gt=0)) -> BaseResponse:
    return get_one_incident(id)


@router.put(
    "/update",
    response_model=BaseResponse,
    summary="Update an existing incident by integer id",
    include_in_schema=is_include_schema(RESOURCE_TAG, "update"),
)
def update(dto: IncidentUpdateDTO) -> BaseResponse:
    return update_incident(dto)


@router.delete(
    "/delete",
    response_model=BaseResponse,
    summary="Delete an incident by integer id",
    include_in_schema=is_include_schema(RESOURCE_TAG, "delete"),
)
def delete(id: int = Query(..., gt=0)) -> BaseResponse:
    return delete_incident(id)
