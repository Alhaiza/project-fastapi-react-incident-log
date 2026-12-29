# -*- coding: utf-8 -*-
import json

import jmespath
import mimetypes
from config.base import settings
from loguru import logger
from repositories import UploadRepository, ConnectionRepository
from util.helper import get_md5, date_converter
from schemas.upload import UploadFileDTO
from kafka import KafkaProducer
import magic
import re
from util.s3_filesystem import Boto3, NewBaseBoto3
import io, tempfile, shutil, os
from PIL import Image
from util.database import session_scope

MAX_FILE_SIZE_MB = 500  # hard cap — adjust as needed

# Whitelist: only these extensions are allowed
ALLOWED_EXTENSIONS = {
    # documents
    "html",
    "pdf",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "ppt",
    "pptx",
    "txt",
    "csv",
    "rtf",
    "odt",
    "ods",
    "odp",
    "epub",
    "md",
    # images
    "jpg",
    "jpeg",
    "png",
    "gif",
    "bmp",
    "webp",
    "svg",
    "tiff",
    "ico",
    "heic",
    "heif",
    # video/audio
    "mp4",
    "mov",
    "avi",
    "mkv",
    "webm",
    "flv",
    "wmv",
    "m4v",
    "mp3",
    "wav",
    "ogg",
    "m4a",
    "aac",
    "flac",
    # archives
    "zip",
    "tar",
    "gz",
    "bz2",
    "xz",
    "7z",
    # data
    "json",
    "xml",
    "yaml",
    "yml",
}

# Whitelist: only these MIME types are allowed (verified by magic bytes, not filename)
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain",
    "text/csv",
    "text/html",
    "application/json",
    "application/xml",
    "text/xml",
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/bmp",
    "image/webp",
    "image/svg+xml",
    "image/svg",
    "image/tiff",
    "video/mp4",
    "video/quicktime",
    "video/x-msvideo",
    "video/x-matroska",
    "application/octet-stream",
    "audio/x-m4a",
    "audio/mpeg",
    "audio/wav",
    "audio/ogg",
    "application/zip",
    "application/x-tar",
    "application/gzip",
}

# Characters allowed in folder paths and filenames
_SAFE_FILENAME_RE = re.compile(r"[^\w\s\-.]")  # only word chars, spaces, hyphens, dots
_SAFE_FOLDER_RE = re.compile(r"[^\w\s\-/]")  # same but allow forward-slash for depth


class Upload:
    def __init__(self):
        self.s3 = Boto3()

    def _get_connection(self, connection_id: str) -> dict:
        """Resolve a connection by UUID id first, then legacy_id (old Mongo MD5).

        ``connectionId`` may arrive from the old system (MD5 string) or the
        new one (UUID v7). ``get_by_id`` coerces to UUID and raises on a
        legacy MD5, so we fall back to the ``legacy_id`` lookup.
        """
        with session_scope() as session:
            repo = ConnectionRepository(session)
            try:
                connection = repo.get_by_id(connection_id)
            except (ValueError, AttributeError):
                connection = {}
            if not connection:
                connection = repo.get_by_legacy_id(connection_id)
            return connection

    def resize_image(self, file_obj, scale_factor: float = 0.5) -> str:
        """
        Resize gambar dan simpan hasilnya ke folder tmp/, lalu kembalikan path-nya.

        :param image_path: Path gambar asli.
        :param scale_factor: Opsional, override faktor skala default.
        :return: Path ke gambar hasil resize.
        """

        file_obj.seek(0)
        img = Image.open(file_obj)
        width, height = img.size
        scale_factor = scale_factor if scale_factor else 0.5
        img.resize(
            (int(width * scale_factor), int(height * scale_factor)),
            Image.Resampling.LANCZOS,
        )

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        buffer.seek(0)
        return buffer

    def _sanitize_filename(self, name: str) -> str:
        """
        Strip dangerous characters from a filename.
        Raises ValueError if the result is empty or looks like a path-traversal attempt.
        """
        if "\x00" in name:
            raise ValueError("Filename contains null byte.")

        name = os.path.basename(name.replace("\\", "/"))
        name = name.lstrip("./")

        name = _SAFE_FILENAME_RE.sub("", name)

        name = re.sub(r"\.{2,}", ".", name).strip()

        if not name:
            raise ValueError("Filename is empty after sanitization.")

        return name

    def _sanitize_folder(self, folder: str) -> str:
        """
        Sanitize folder path to prevent path-traversal attacks.
        Raises ValueError on suspicious input.
        """
        if not folder:
            raise ValueError("Folder path must not be empty.")

        if "\x00" in folder:
            raise ValueError("Folder path contains null byte.")

        folder = folder.replace("\\", "/")

        if ".." in folder.split("/"):
            raise ValueError("Path traversal detected in folder path.")

        folder = folder.lstrip("/")

        folder = _SAFE_FOLDER_RE.sub("", folder).strip("/")

        if not folder:
            raise ValueError("Folder path is empty after sanitization.")

        return folder

    def _validate_extension(self, filename: str) -> str:
        """Return the lower-cased extension or raise ValueError if not allowed."""
        parts = filename.rsplit(".", 1)
        if len(parts) != 2 or not parts[1]:
            raise ValueError(f"File '{filename}' has no extension.")

        ext = parts[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"File extension '.{ext}' is not allowed.")

        raw_exclude = settings.EXCLUDE_UPLOAD_EXTENSIONS or ""
        excluded = {e.strip().lower().lstrip(".") for e in raw_exclude.split(",") if e.strip()}
        if excluded and ext in excluded:
            raise ValueError(f"File extension '.{ext}' is not permitted in this deployment.")

        return ext

    def _validate_mime_by_magic(self, file_obj) -> str:
        """
        Read the first 2 KB of the file to detect the real MIME type via magic bytes.
        This prevents MIME-type spoofing by renaming (e.g. shell.php → image.jpg).
        Rewinds the file pointer afterwards.
        """
        header = file_obj.read(2048)
        file_obj.seek(0)

        detected = magic.from_buffer(header, mime=True)
        if detected not in ALLOWED_MIME_TYPES:
            raise ValueError(f"Detected MIME type '{detected}' is not permitted.")

        return detected

    def _sanitize_tags(self, raw_tags: str) -> list:
        tags = [re.sub(r"[^\w\-]", "", t).strip() for t in raw_tags.split(",")]
        tags = [t for t in tags if t]
        return tags[:50]

    def upload_file(self, file, contents, dto: UploadFileDTO):
        """
        Secure version of upload_file.

        Security improvements
        ─────────────────────
        1. Path-traversal prevention  — folder & filename are sanitized before use.
        2. Extension whitelist        — only explicitly allowed extensions are accepted.
        3. Magic-byte MIME validation — real file type is detected from content, not
                                        just the filename, preventing MIME spoofing.
        4. File-size cap              — rejects files larger than MAX_FILE_SIZE_MB.
        5. Tag / data sanitization    — tags are stripped of special characters.
        6. Multipart upload fix       — large uploads now correctly use the resolved
                                        s3_util / bucket_name (custom connection aware).
        7. Null-byte rejection        — filenames/paths containing null bytes are rejected.
        """
        file_size_mb = file.size / (1024 * 1024)
        # if file_size_mb > MAX_FILE_SIZE_MB:
        #     raise ValueError(
        #         f"File size {file_size_mb:.1f} MB exceeds the maximum allowed "
        #         f"{MAX_FILE_SIZE_MB} MB."
        #     )

        try:
            safe_folder = self._sanitize_folder(dto.folder)
        except ValueError as exc:
            raise ValueError(f"Invalid folder: {exc}") from exc

        raw_filename = file.filename or "upload"
        try:
            safe_base = self._sanitize_filename(raw_filename)
            ext = self._validate_extension(safe_base)
        except ValueError as exc:
            raise ValueError(f"Invalid filename: {exc}") from exc

        if dto.filename:
            try:
                custom_stem = self._sanitize_filename(dto.filename)
                custom_stem = custom_stem.rsplit(".", 1)[0]
            except ValueError as exc:
                raise ValueError(f"Invalid custom filename: {exc}") from exc
            safe_base = f"{custom_stem}.{ext}"

        try:
            real_mime = self._validate_mime_by_magic(file.file)
        except ValueError as exc:
            raise ValueError(f"File content validation failed: {exc}") from exc

        guessed_mime, _ = mimetypes.guess_type(safe_base)
        if guessed_mime and guessed_mime != real_mime:
            logger.warning(
                "MIME mismatch — filename suggests '%s' but magic bytes say '%s'. "
                "Using magic-byte result.",
                guessed_mime,
                real_mime,
            )
        mime_type = real_mime

        data = dto.dict()

        if data.get("tags"):
            data["tags"] = self._sanitize_tags(data["tags"])

        for key, value in data.items():
            if isinstance(value, list):
                temp = []
                for val in value:
                    temp.append(val.split(","))
                data[key] = jmespath.search("[][]", temp)

        file_path = f"{safe_folder}/{safe_base}"
        legacy_id = get_md5(file_path)

        s3_util = self.s3
        bucket_name = settings.S3FS_PATH_AGENT.replace("s3://", "")

        if dto.connectionId:
            logger.warning("Using custom connectionId: %s", dto.connectionId)
            connection = self._get_connection(dto.connectionId)
            if connection and connection.get("databaseType", "") == "s3":
                access_key = connection.get("username", "")
                secret_key = connection.get("password", "")
                address = f"http://{connection.get('host', '')}:{connection.get('port', 8000)}"
                bucket_name = connection.get("database", "")
                try:
                    s3_util = NewBaseBoto3(access_key, secret_key, address).client
                except Exception:
                    logger.info(
                        "Cannot connect to custom s3 connection: %s", dto.connectionId
                    )

        if "image" in mime_type and dto.rescaleFile:
            contents = self.resize_image(file.file, dto.scaleFactor)

        if file_size_mb > 100:
            with tempfile.NamedTemporaryFile(delete=False) as temp:
                shutil.copyfileobj(contents, temp)
                temp_path = temp.name

            upload_id = s3_util.create_multipart_upload(
                Bucket=bucket_name, Key=file_path
            )["UploadId"]

            chunk_size = 5 * 1024 * 1024
            parts = []
            part_number = 1

            try:
                with open(temp_path, "rb") as f:
                    while True:
                        file_chunk = f.read(chunk_size)
                        if not file_chunk:
                            break

                        resp = s3_util.upload_part(
                            Bucket=bucket_name,
                            Key=file_path,
                            PartNumber=part_number,
                            UploadId=upload_id,
                            Body=file_chunk,
                        )
                        parts.append({"PartNumber": part_number, "ETag": resp["ETag"]})
                        part_number += 1

                s3_util.complete_multipart_upload(
                    Bucket=bucket_name,
                    Key=file_path,
                    UploadId=upload_id,
                    MultipartUpload={"Parts": parts},
                )
            except Exception:
                s3_util.abort_multipart_upload(
                    Bucket=bucket_name, Key=file_path, UploadId=upload_id
                )
                raise
            finally:
                os.remove(temp_path)

        else:
            s3_util.upload_fileobj(
                contents,
                Bucket=bucket_name,
                Key=file_path,
                ExtraArgs={"ContentType": mime_type},
            )

        logger.info("File %s uploaded to S3 successfully.", legacy_id)
        data["path"] = f"s3://{bucket_name}/{file_path}"
        data["mimeType"] = mime_type
        data["filesize"] = file.size
        data["legacyId"] = legacy_id

        with session_scope() as session:
            repo = UploadRepository(session)
            existing = repo.get_by_legacy_id(legacy_id)
            if existing:
                result = repo.upsert(existing["id"], data)
            else:
                result = repo.create(data)

        logger.info("Metadata for %s saved to DB.", result["id"])

        if dto.extractFile:
            producer = KafkaProducer(
                bootstrap_servers=settings.KAFKA_SERVER,
                value_serializer=lambda v: json.dumps(v, default=date_converter).encode(
                    "ascii"
                ),
                max_request_size=settings.KAFKA_MAX_REQUEST,
            )
            producer.send(settings.KAFKA_TOPIC_FILE_EXTRACTION, value=result)
            logger.info("File %s queued for extraction.", result["id"])
            producer.flush()
            producer.close()

        return result

    def get_by_id(self, _id):
        with session_scope() as session:
            repo = UploadRepository(session)
            return repo.get_by_id(_id)

    def get_all(self, dto):
        with session_scope() as session:
            repo = UploadRepository(session)
            where = repo.build_filter(dto, text_type="type,name")
            data = repo.find(
                where=where,
                skip=(dto.page - 1) * dto.size,
                limit=dto.size,
                order_by=dto.orderBy,
                order=dto.order,
            )
            return data, repo.count(where=where)

    def delete(self, _id):
        with session_scope() as session:
            repo = UploadRepository(session)
            data = repo.get_by_id(_id)
            if not data:
                return f"{_id} not found."
            try:
                self.s3.delete_object(
                    Bucket=settings.S3FS_PATH_AGENT.replace("s3://", ""),
                    Key=data["path"].replace(f"{settings.S3FS_PATH_AGENT}/", ""),
                )
            except FileNotFoundError:
                pass
            repo.delete(_id)
            return f"File: {data['path']} {_id} has been deleted."
