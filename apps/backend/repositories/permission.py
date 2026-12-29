"""Repository for the ``permissions`` table."""
from models.permission import Permission as PermissionModel
from repositories.base import BaseSQLRepository


class PermissionRepository(BaseSQLRepository):
    model = PermissionModel
