"""Repository for the ``uploads`` table."""
from models.upload import Upload as UploadModel
from repositories.base import BaseSQLRepository


class UploadRepository(BaseSQLRepository):
    model = UploadModel
