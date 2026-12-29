"""Repository for the ``roles`` table."""
from models.role import Role as RoleModel
from repositories.base import BaseSQLRepository


class RoleRepository(BaseSQLRepository):
    model = RoleModel
