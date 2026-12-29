"""Repository for the ``groups`` table."""
from models.group import Group as GroupModel
from repositories.base import BaseSQLRepository


class GroupRepository(BaseSQLRepository):
    model = GroupModel
