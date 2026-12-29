# -*- coding: utf-8 -*-
"""User service — business logic only.

Ported from the Mongo ``BaseMongoRepository`` version. All data access goes
through :class:`UserRepository` / :class:`UserStatusRepository` inside a
``session_scope``; this service never touches ORM models or SQL directly.

Password hashing delegates to ``util.helper.encrypt`` (bcrypt). Email censure
+ password masking keep the raw hash off any response payload.
"""
from datetime import datetime, timedelta, timezone
from typing import Literal

from loguru import logger

from repositories import UserRepository, UserStatusRepository
from schemas.user import (
    UserDTO,
    UpdateUserDTO,
    ResetPasswordDTO,
    FindUserDTO,
)
from util.database import session_scope
from util.helper import encrypt, censor_email, get_md5


class User:
    def add(self, dto: UserDTO):
        legacy_id = get_md5(f"{dto.email}-{dto.phone}")
        with session_scope() as session:
            repo = UserRepository(session)
            if repo.get_by_legacy_id(legacy_id):
                logger.info("User already exist")
                raise Exception("User already exist!")

        return self.add_or_update_process(dto.dict(), legacy_id)

    def update(self, dto: UpdateUserDTO):
        return self._update(dto)

    def update_profile(self, dto: UpdateUserDTO):
        return self._update(dto)

    def _update(self, dto: UpdateUserDTO):
        data = self.get_by_id(dto.id)
        if not data:
            return f"There is no data with id: {dto.id}"

        param_update = UpdateUserDTO(**data).dict()
        dto_dict = {k: v for k, v in dto.dict().items() if v is not None}
        param_update.update(dto_dict)

        if dto_dict.get("password") is None:
            param_update["password"] = None
        if dto_dict.get("email") is None:
            param_update["email"] = None

        return self.add_or_update_process(param_update, dto.id)

    def get_by_id(self, _id):
        with session_scope() as session:
            repo = UserRepository(session)
            data = repo.get_by_id(_id)
        if data:
            data["email"] = censor_email(data["email"])
            data["password"] = "##########"
            return data
        return {}

    def get_one(self, id: str):
        with session_scope() as session:
            repo = UserRepository(session)
            data = repo.get_by_id(id)
        if data:
            data["password"] = "##########"
        return data

    def get_one_by_username(self, username: str):
        with session_scope() as session:
            repo = UserRepository(session)
            data = repo.get_by_username(username)
        if data:
            data["password"] = "##########"
        return data

    def check_unique(self, check_field: Literal["email", "username", "phone"], value):
        with session_scope() as session:
            repo = UserRepository(session)
            return {"status": repo.check_unique(check_field, value)}

    def reset_password(self, dto: ResetPasswordDTO):
        with session_scope() as session:
            repo = UserRepository(session)
            data = repo.get_by_id(dto.id)
            if not data:
                raise Exception("Account is not found!")
            repo.update(dto.id, {"password": encrypt(dto.password)})
            data["password"] = "##########"
            return data

    def add_or_update_process(self, data, _id):
        is_update = "id" in data
        with session_scope() as session:
            repo = UserRepository(session)
            if is_update:
                data.pop("id")
                data.pop("password")
                if "email" in data and not data["email"]:
                    old_account = repo.get_by_id(_id)
                    data["email"] = old_account["email"]
                else:
                    match_account = repo.find_conflicting(
                        data.get("email"),
                        data.get("username"),
                        data.get("phone"),
                        _id,
                    )
                    if match_account:
                        raise Exception("Email, Username or Phone already exists!")
                result = repo.update(_id, data)
            else:
                data["password"] = encrypt(data["password"])
                existing = repo.get_by_legacy_id(_id)
                if existing:
                    result = repo.update(existing["id"], data)
                else:
                    data["legacyId"] = _id
                    result = repo.create(data)

        logger.success(f"{_id} has been inserted.")
        if result.get("email"):
            result["email"] = censor_email(result["email"])
        result["password"] = "##########"
        return result

    def delete(self, _id):
        with session_scope() as session:
            repo = UserRepository(session)
            repo.delete(_id)
        return f"{_id} has been deleted."

    def get_all(self, dto: FindUserDTO):
        with session_scope() as session:
            repo = UserRepository(session)
            where = repo.build_filter(
                dto, text_type="username,fullname,email", additional_ignore="online"
            )
            if dto.online:
                where.append(
                    repo.active_filter(
                        datetime.now(timezone.utc) - timedelta(minutes=5)
                    )
                )
            data = repo.find(
                where=where,
                skip=(dto.page - 1) * dto.size,
                limit=dto.size,
                order_by=dto.orderBy,
                order=dto.order,
            )
            for datum in data:
                datum["password"] = "##########"
            return data, repo.count(where=where)

    # * ================== USER STATUS ==================
    def set_user_status(self, dto):
        if dto.id is None:
            raise Exception("id cannot be null !")
        data = {"lastActive": datetime.now(timezone.utc)}
        return self.add_or_update_user_status_process(data, dto.id)

    def get_user_status_by_id(self, id: str):
        with session_scope() as session:
            repo = UserStatusRepository(session)
            return repo.get_by_id(id)

    def add_or_update_user_status_process(self, data, _id):
        if "id" in data:
            data.pop("id")
        with session_scope() as session:
            repo = UserStatusRepository(session)
            result = repo.upsert(_id, data)
        logger.success(f"{_id} has been inserted.")
        return result
