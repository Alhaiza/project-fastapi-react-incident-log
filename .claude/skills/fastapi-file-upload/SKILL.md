---
name: fastapi-file-upload
description: "S3 object storage integration, file upload security validation, multipart upload for large files, image resizing with Pillow, and Kafka extraction queuing. Use when implementing file upload endpoints, S3/MinIO storage, attachment handling, or any feature that accepts user file uploads in a be-fastapi FastAPI project."
---

# file-upload — S3 Storage & File Upload (be-fastapi)

## Use this skill when

- Implementing a file upload endpoint (`POST /upload/upload-file`)
- Setting up S3/MinIO object storage integration (`util/s3_filesystem.py`)
- Using the `Boto3` singleton for the default S3 client
- Adding file upload security (extension whitelist, MIME validation, path sanitization)
- Handling large file uploads (>100MB) with S3 multipart upload
- Resizing images before upload with Pillow
- Queuing files for async extraction via Kafka
- Configuring S3-related environment variables

## Patterns (do this)

| Pattern | Example |
| --- | --- |
| Use `Boto3()` singleton for default S3 client | `self.s3 = Boto3()` in `Upload.__init__` |
| Use `NewBaseBoto3` for custom S3 connections | `NewBaseBoto3(access_key, secret_key, address).client` |
| Validate extension against `ALLOWED_EXTENSIONS` | `_validate_extension(filename)` before any I/O |
| Validate MIME via magic bytes, not filename | `magic.from_buffer(header, mime=True)` against `ALLOWED_MIME_TYPES` |
| Sanitize filenames before constructing paths | `_sanitize_filename(name)` + `_sanitize_folder(folder)` |
| Multipart upload for files >100MB | `create_multipart_upload` → `upload_part` loop → `complete_multipart_upload` |
| Abort multipart on failure | `abort_multipart_upload` in `except` block |
| Resize images before upload when `rescaleFile=True` | `Image.open(file_obj)` → `.resize()` → JPEG buffer |
| Queue extraction via Kafka when `extractFile=True` | `KafkaProducer.send(settings.KAFKA_TOPIC_FILE_EXTRACTION, value=data)` |
| Resolve custom connection via repository | `_get_connection(connection_id)` → `ConnectionRepository` |
| Build file path as `{folder}/{filename}` | `file_path = f"{safe_folder}/{safe_base}"` |
| Deterministic ID from file path | `legacy_id = get_md5(file_path)` |
| Store metadata in PostgreSQL after S3 upload | `session_scope()` + `UploadRepository.upsert(legacy_id, data)` |

## Anti-patterns (don't do this)

| Anti-pattern | Use instead |
| --- | --- |
| Trusting file extension from `file.filename` alone | Always validate MIME via `magic.from_buffer()` on actual file bytes |
| Building S3 paths without sanitization | `_sanitize_filename()` + `_sanitize_folder()` before path construction |
| Using `file.filename` directly in S3 keys | Sanitize first — strip null bytes, path traversal (`..`, `./`), special chars |
| `boto3.client("s3", ...)` ad-hoc in service | `Boto3()` (singleton) or `NewBaseBoto3(...)` (custom connection) |
| Creating `s3fs.S3FileSystem` directly | `S3FileSystem()` singleton — always use the wrapper class |
| Uploading large files with `upload_fileobj` | Use multipart upload for files >100MB |
| Leaving multipart uploads dangling on error | Always `abort_multipart_upload` in the `except` block |
| Hardcoding `bucket_name` in service | `settings.S3FS_PATH_AGENT.replace("s3://", "")` |
| Skipping MIME-type warning on mismatch | Log a warning when `guessed_mime != real_mime` |
| Returning raw S3 response to router | Service returns metadata dict; router wraps in `BaseResponse` |
| Accessing `self.collection` / `self.collection_view` | Use `session_scope()` + `UploadRepository` |

---

## Overview

This skill covers the complete file upload pipeline in the be-fastapi FastAPI boilerplate: S3 client setup, secure file validation, small-file and multipart upload, image preprocessing, and optional Kafka extraction queuing. The upload feature uses **five boilerplate layers** working together:

```
util/s3_filesystem.py   ← S3 client singletons (s3fs + boto3 variants)
schemas/upload.py       ← UploadFileDTO, UploadFindDTO
models/upload.py        ← SQLAlchemy ORM table ``uploads``
repositories/upload.py  ← UploadRepository (BaseSQLRepository)
service/upload.py       ← Upload business logic + security validation
router/upload.py        ← Upload endpoints (upload-file, delete, get-all, get-one)
```

---

## S3 Client Classes (`util/s3_filesystem.py`)

Five classes provide S3 access at different abstraction levels and for different use cases:

| Class | Library | Singleton? | Use Case |
|-------|---------|------------|----------|
| `S3FileSystem` | `s3fs` | Yes | High-level filesystem operations (ls, open, rm) |
| `BaseBoto3` | `boto3` | Yes (per-args) | Low-level S3 operations with custom credentials |
| `NewBaseBoto3` | `boto3` | No (instance per call) | Custom S3 connections with `addressing_style: "path"` |
| `Boto3` | `boto3` | Yes | Default S3 client using `settings.S3FS_*` |

### When to use each

```
Need default S3 (env credentials)?
├─ High-level fs ops (ls, rm, open)? → S3FileSystem()
└─ Low-level S3 API (upload, multipart)? → Boto3()   (default singleton)

Need custom S3 connection (connectionId)?
└─ NewBaseBoto3(access_key, secret_key, address).client
```

### Boto3 (default singleton)

```python
class Boto3:
    instance = None
    def __new__(cls, *args, **kwargs):
        if cls.instance is None:
            cls.instance = boto3.client("s3",
                aws_access_key_id=settings.S3FS_KEY,
                aws_secret_access_key=settings.S3FS_SECRET,
                endpoint_url=settings.S3FS_END_POINT)
        return cls.instance
```

The `Upload` service instantiates it directly in `__init__`:

```python
from util.s3_filesystem import Boto3, NewBaseBoto3

class Upload:
    def __init__(self):
        self.s3 = Boto3()
```

### NewBaseBoto3 (custom connection, not a singleton)

```python
class NewBaseBoto3:
    def __init__(self, aws_access_key_id, aws_secret_access_key, endpoint_url):
        self.client = boto3.client("s3",
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
            endpoint_url=endpoint_url,
            config=Config(s3={"addressing_style": "path"}),
        )
```

> `NewBaseBoto3` uses `addressing_style: "path"` — required for MinIO and some S3-compatible stores that don't support virtual-hosted-style addressing.


---

## File Upload Security (7 Measures)

The upload service implements seven layers of security validation. Every one must be preserved when modifying the upload flow.

### 1. Null-Byte Rejection

```python
if "\x00" in name:
    raise ValueError("Filename contains null byte.")
```

### 2. Extension Whitelist

```python
ALLOWED_EXTENSIONS = {
    "html","pdf","doc","docx","xls","xlsx","ppt","pptx","txt","csv",
    "rtf","odt","ods","odp","epub","md",
    "jpg","jpeg","png","gif","bmp","webp","svg","tiff","ico","heic","heif",
    "mp4","mov","avi","mkv","webm","flv","wmv","m4v",
    "mp3","wav","ogg","m4a","aac","flac",
    "zip","tar","gz","bz2","xz","7z",
    "json","xml","yaml","yml",
}
```

Also checks `settings.EXCLUDE_UPLOAD_EXTENSIONS` for deployment-specific exclusions.

### 3. MIME Validation via Magic Bytes

```python
header = file_obj.read(2048)
file_obj.seek(0)
detected = magic.from_buffer(header, mime=True)
if detected not in ALLOWED_MIME_TYPES:
    raise ValueError(f"Detected MIME type '{detected}' is not permitted.")
```

This prevents MIME-type spoofing — a file renamed from `shell.php` to `image.jpg` will still be detected as `text/x-php` and rejected.

### 4. MIME Mismatch Warning

```python
guessed_mime, _ = mimetypes.guess_type(safe_base)
if guessed_mime and guessed_mime != real_mime:
    logger.warning("MIME mismatch — filename suggests '%s' but magic bytes say '%s'.",
                   guessed_mime, real_mime)
```

Always use the magic-byte result (`real_mime`), never the guessed type.

### 5. Filename Sanitization

```python
name = os.path.basename(name.replace("\\", "/"))
name = name.lstrip("./")
name = _SAFE_FILENAME_RE.sub("", name)   # [^\w\s\-.]
name = re.sub(r"\.{2,}", ".", name).strip()
```

### 6. Folder (Path) Sanitization

```python
folder = folder.replace("\\", "/")
if ".." in folder.split("/"):
    raise ValueError("Path traversal detected in folder path.")
folder = folder.lstrip("/")
folder = _SAFE_FOLDER_RE.sub("", folder).strip("/")
```

### 7. Tag Sanitization

```python
tags = [re.sub(r"[^\w\-]", "", t).strip() for t in raw_tags.split(",")]
tags = [t for t in tags if t]
return tags[:50]   # cap at 50 tags
```

---

## Upload Workflow

```
POST /upload/upload-file
    │
    ├──► 1. Validate folder   → _sanitize_folder(dto.folder)
    ├──► 2. Validate filename → _sanitize_filename(raw) + _validate_extension()
    ├──► 3. Override filename → if dto.filename: custom_stem + ext
    ├──► 4. Validate content  → _validate_mime_by_magic(file.file)
    ├──► 5. Sanitize tags     → _sanitize_tags(dto.tags)
    ├──► 6. Resolve S3 client → self.s3 (Boto3) or NewBaseBoto3 (custom connectionId)
    │
    ├──► 7. Image resize?     → resize_image(file, scaleFactor) → buffer
    │
    ├──► 8. Upload to S3
    │       ├─ ≤100MB → s3_util.upload_fileobj(contents, Bucket, Key, ExtraArgs)
    │       └─ >100MB → multipart: create → upload_part loop → complete
    │                     (abort on failure)
    │
    ├──► 9. Save metadata     → session_scope() + UploadRepository.upsert(legacy_id, data)
    │
    └──► 10. Kafka extraction? → producer.send(KAFKA_TOPIC_FILE_EXTRACTION, data)
```

### Multipart Upload (>100MB)

```python
# Initiate
upload_id = s3_util.create_multipart_upload(Bucket=bucket, Key=key)["UploadId"]

# Upload chunks (5 MB each)
chunk_size = 5 * 1024 * 1024
while True:
    chunk = f.read(chunk_size)
    if not chunk: break
    resp = s3_util.upload_part(Bucket=bucket, Key=key,
                                PartNumber=part_number, UploadId=upload_id,
                                Body=chunk)
    parts.append({"PartNumber": part_number, "ETag": resp["ETag"]})

# Complete or abort
try:
    s3_util.complete_multipart_upload(Bucket=bucket, Key=key,
                                       UploadId=upload_id,
                                       MultipartUpload={"Parts": parts})
except Exception:
    s3_util.abort_multipart_upload(Bucket=bucket, Key=key, UploadId=upload_id)
    raise
```

> **Critical:** Always wrap multipart in try/except with `abort_multipart_upload` in the except block. Uncompleted multipart uploads consume S3 storage and may incur costs.

### Image Resize

```python
def resize_image(self, file_obj, scale_factor: float = 0.5) -> str:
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
```

Triggered when `dto.rescaleFile=True` and the MIME type contains `"image"`.

### Custom S3 Connection (connectionId)

```python
def _get_connection(self, connection_id: str) -> dict:
    with session_scope() as session:
        repo = ConnectionRepository(session)
        try:
            connection = repo.get_by_id(connection_id)
        except (ValueError, AttributeError):
            connection = {}
        if not connection:
            connection = repo.get_by_legacy_id(connection_id)
        return connection
```

The connection record holds `databaseType`, `username`, `password`, `host`, `port`, and `database`. When `databaseType == "s3"`, build the endpoint and use `NewBaseBoto3` (not `Boto3`) — it creates a fresh client per request with `addressing_style: "path"`.


---

## Required Configuration

### Environment Variables

Add to `.env` and `config/base.py`:

```python
# config/base.py — inside BaseSetting:
S3FS_KEY: str
S3FS_SECRET: str
S3FS_END_POINT: str
S3FS_PATH_AGENT: str           # e.g. "s3://my-bucket/uploads"
KAFKA_SERVER: Optional[str] = Field(default=None)
KAFKA_TOPIC_FILE_EXTRACTION: Optional[str] = Field(default=None)
KAFKA_MAX_REQUEST: Optional[int] = Field(default=1048576)
EXCLUDE_UPLOAD_EXTENSIONS: Optional[str] = Field(default=None)
```

```env
# .env: (keys carry the BE_ prefix; fields above do not)
BE_S3FS_KEY=
BE_S3FS_SECRET=
BE_S3FS_END_POINT=
BE_S3FS_PATH_AGENT=
BE_KAFKA_SERVER=
BE_KAFKA_TOPIC_FILE_EXTRACTION=
BE_KAFKA_MAX_REQUEST=1048576
BE_EXCLUDE_UPLOAD_EXTENSIONS=""
```

No `MONGO_COLLECTION_UPLOAD` / `MONGO_COLLECTION_CONNECTION` keys — the `uploads` and `connections` tables are created by Alembic migrations.

### Dependencies

Add to `requirements.txt`:
```
s3fs
boto3
python-magic
Pillow
kafka-python
```

---

## Router/Schema Conventions

The upload router follows the standard [`fastapi-api-design`](../fastapi-api-design/SKILL.md) conventions:

| Endpoint | Method | Path | Notes |
|----------|--------|------|-------|
| Upload file | `POST` | `/upload/upload-file` | `UploadFile` + `UploadFileDTO` via `Depends()` |
| Delete | `DELETE` | `/upload/delete?id=...` | Query param `id` |
| Get all | `POST` | `/upload/get-all` | `UploadFindDTO` body with pagination |
| Get one | `GET` | `/upload/get-one?id=...` | Query param `id` |

### Key difference from standard CRUD routers

The upload endpoint uses `UploadFile` from FastAPI, not a JSON body:

```python
@router.post("/upload-file", include_in_schema=is_include_schema(tag, "upload-file"))
def upload_file(file: UploadFile = File(...), dto: UploadFileDTO = Depends()):
```

`UploadFileDTO` is used as a `Depends()` — FastAPI parses the non-file form fields into the DTO. This means all DTO fields must be `Optional` with defaults (the file itself carries `file`).

### UploadFileDTO

```python
class UploadFileDTO(BaseModel):
    folder: Optional[str] = Field(default="agent")
    tags: Optional[str] = Field(default=None)
    widgetId: Optional[str] = Field(default=None)
    extractFile: Optional[bool] = Field(default=False)
    rescaleFile: Optional[bool] = Field(default=False)
    scaleFactor: Optional[float] = Field(default=None)
    workspaceId: Optional[str] = Field(default=None)
    dashboardId: Optional[str] = Field(default=None)
    connectionId: Optional[str] = Field(default=None)
    filename: Optional[str] = Field(default=None)
    createdBy: str   # required — who uploaded this
```

---

## Checklist: Implementing File Upload

1. Add S3 env vars to `config/base.py` (`S3FS_KEY`, `S3FS_SECRET`, `S3FS_END_POINT`, `S3FS_PATH_AGENT`, etc.)
2. Add S3 env vars to `.env` with actual values
3. Create or verify `util/s3_filesystem.py` with `Boto3`, `S3FileSystem`, `NewBaseBoto3`
4. Add dependencies to `requirements.txt`: `s3fs`, `boto3`, `python-magic`, `Pillow`, `kafka-python`
5. Create `schemas/upload.py` with `UploadFileDTO` and `UploadFindDTO`
6. Create `models/upload.py` (table `uploads`) + Alembic migration
7. Create `repositories/upload.py` (`UploadRepository`, `model = Upload`)
8. Create `service/upload.py` with `class Upload` — include all 7 security validations
9. Create `router/upload.py` — `router_param_builder(tag)`, `BaseResponse`, `is_include_schema`
10. Register in `api.py` (`ROUTER_MODULES` dict)
11. Verify: `grep S3FS_ config/base.py` shows all S3 env vars
12. Verify: upload a test file and confirm metadata lands in the `uploads` table

---

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Forgetting to instantiate `self.s3 = Boto3()` in `Upload.__init__` | `from util.s3_filesystem import Boto3` |
| Using `upload_fileobj` for files >100MB | Check `file_size_mb > 100` and use multipart upload |
| Not aborting multipart on failure | Always `abort_multipart_upload` in the `except` block |
| Building S3 key from unsanitized `file.filename` | Always call `_sanitize_filename()` first |
| Using `file.filename` extension for MIME detection | Always use `magic.from_buffer()` on file content bytes |
| Not rewinding file pointer after reading | `file_obj.seek(0)` after every read — `magic` and `Pillow` both consume the pointer |
| Forgetting `ContentType` in `upload_fileobj` `ExtraArgs` | `ExtraArgs={"ContentType": mime_type}` — required for correct S3 serving |
| Using `settings.S3FS_PATH_AGENT` directly as bucket name | Strip the `s3://` prefix: `settings.S3FS_PATH_AGENT.replace("s3://", "")` |
| Accessing `self.collection` / `self.collection_view` | Use `session_scope()` + `UploadRepository` |
| Mixing `def` (sync) with async Kafka producer | `KafkaProducer` is sync — the upload handler should be `def`, not `async def` |

---

> **Related skills:**
> - [`fastapi-api-design`](../fastapi-api-design/SKILL.md) — Router/schema conventions, response envelope, endpoint patterns
> - [`fastapi-data`](../fastapi-data/SKILL.md) — Repository layer, session_scope, SQLAlchemy query builder
> - [`fastapi-database`](../fastapi-database/SKILL.md) — PostgreSQL table naming and `DATABASE_URL` conventions
> - [`fastapi-database-init`](../fastapi-database-init/SKILL.md) — Pattern for adding new external services (S3 follows the same layered pattern)
> - [`fastapi-file-naming`](../fastapi-file-naming/SKILL.md) — File naming and module registration
> - [`fastapi-dependency-constraints`](../fastapi-dependency-constraints/SKILL.md) — Adding `s3fs`, `boto3`, `python-magic`, `Pillow`, `kafka-python`
