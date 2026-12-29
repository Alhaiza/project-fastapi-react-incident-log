# -*- coding: utf-8 -*-
"""Role service — ported from Mongo to PostgreSQL (Phase 6)."""
import json

from loguru import logger

from repositories import RoleRepository
from schemas.role import RoleDTO, UpdateRoleDTO
from util.database import session_scope
from util.helper import get_md5


class Role:
    def add(self, dto: RoleDTO):
        legacy_id = get_md5(json.dumps(dto.dict()))
        with session_scope() as session:
            repo = RoleRepository(session)
            if repo.get_by_legacy_id(legacy_id):
                logger.info("Role already exist")
                raise Exception("data role already exist!")
            data = dto.dict()
            data["legacyId"] = legacy_id
            return repo.create(data)

    def update(self, dto: UpdateRoleDTO):
        with session_scope() as session:
            repo = RoleRepository(session)
            if repo.get_by_id(dto.id):
                return repo.upsert(dto.id, dto.dict())
            return f"There is no data with id: {dto.id}"

    def get_by_id(self, _id):
        with session_scope() as session:
            repo = RoleRepository(session)
            return repo.get_by_id(_id)

    def delete(self, _id):
        with session_scope() as session:
            repo = RoleRepository(session)
            repo.delete(_id)
            return f"{_id} has been deleted."

    def get_all(self, dto):
        with session_scope() as session:
            repo = RoleRepository(session)
            where = repo.build_filter(dto, text_type="name,description")
            data = repo.find(
                where=where,
                skip=(dto.page - 1) * dto.size,
                limit=dto.size,
                order_by=dto.orderBy,
                order=dto.order,
            )
            return data, repo.count(where=where)
