# -*- coding: utf-8 -*-
"""Permission service — ported from Mongo to PostgreSQL (Phase 6)."""
import json

from loguru import logger

from repositories import PermissionRepository
from schemas.permission import PermissionDTO, UpdatePermissionDTO
from util.database import session_scope
from util.helper import get_md5


class Permission:
    def add(self, dto: PermissionDTO):
        legacy_id = get_md5(json.dumps(dto.dict()))
        with session_scope() as session:
            repo = PermissionRepository(session)
            if repo.get_by_legacy_id(legacy_id):
                logger.info("Permission already exist")
                raise Exception("data permission already exist!")
            data = dto.dict()
            data["legacyId"] = legacy_id
            return repo.create(data)

    def update(self, dto: UpdatePermissionDTO):
        with session_scope() as session:
            repo = PermissionRepository(session)
            if repo.get_by_id(dto.id):
                return repo.upsert(dto.id, dto.dict())
            return f"There is no data with id: {dto.id}"

    def update_partial(self, dto: UpdatePermissionDTO):
        with session_scope() as session:
            repo = PermissionRepository(session)
            data = repo.get_by_id(dto.id)
            if not data:
                return f"There is no data with id: {dto.id}"

            dto_dump = dto.model_dump(exclude_defaults=True)
            update_privileges = None
            if dto_dump.get("privileges", None) is not None:
                update_privileges = dto_dump.pop("privileges")
            data.update(dto_dump)

            privileges = data.get("privileges", None)
            if privileges is not None and update_privileges is not None:
                for item in update_privileges:
                    if item.get("id", None) is None:
                        continue
                    index = next(
                        (
                            i
                            for i, d in enumerate(privileges)
                            if d["id"] == item["id"]
                        ),
                        None,
                    )
                    if index is not None:
                        privileges[index] = item
                    else:
                        privileges.append(item)
                data["privileges"] = privileges
            return repo.upsert(dto.id, data)

    def get_by_id(self, _id):
        with session_scope() as session:
            repo = PermissionRepository(session)
            return repo.get_by_id(_id)

    def delete(self, _id):
        with session_scope() as session:
            repo = PermissionRepository(session)
            repo.delete(_id)
            return f"{_id} has been deleted."

    def get_all(self, dto):
        with session_scope() as session:
            repo = PermissionRepository(session)
            where = repo.build_filter(dto, text_type="name,description")
            data = repo.find(
                where=where,
                skip=(dto.page - 1) * dto.size,
                limit=dto.size,
                order_by=dto.orderBy,
                order=dto.order,
            )
            return data, repo.count(where=where)
