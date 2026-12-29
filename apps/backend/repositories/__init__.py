"""Repository layer — the only place that touches ORM models.

Services import from here (e.g. ``from repositories import UserRepository``)
and talk in camelCase dicts. See ``repositories/base.py`` for the generic
CRUD surface and the Mongo→SQL idiom mapping.
"""
from repositories.base import BaseSQLRepository, camel_to_snake, snake_to_camel
from repositories.connection import ConnectionRepository
from repositories.group import GroupRepository
from repositories.incident import IncidentRepository
from repositories.permission import PermissionRepository
from repositories.role import RoleRepository
from repositories.upload import UploadRepository
from repositories.user import UserRepository, UserStatusRepository

__all__ = [
    "BaseSQLRepository",
    "camel_to_snake",
    "snake_to_camel",
    "ConnectionRepository",
    "GroupRepository",
    "IncidentRepository",
    "PermissionRepository",
    "RoleRepository",
    "UploadRepository",
    "UserRepository",
    "UserStatusRepository",
]
