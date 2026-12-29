"""Repository for the ``connections`` table.

Connections hold credentials/host info for external services. ``be-fastapi``
only *reads* them (to resolve a custom S3 target in ``service.upload``), so
the repository exposes read methods plus the standard CRUD surface.
"""
from models.connection import Connection as ConnectionModel
from repositories.base import BaseSQLRepository


class ConnectionRepository(BaseSQLRepository):
    model = ConnectionModel
