import hashlib
import re
from io import BytesIO
from typing import Any

from beanie import PydanticObjectId
from gridfs import AsyncGridFSBucket
from pymongo.asynchronous.database import AsyncDatabase

MAX_RECEIPT_BYTES = 10 * 1024 * 1024
BUCKET_NAME = "receipts"

_MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"%PDF-", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


def detect_media_type(data: bytes) -> str | None:
    for signature, media_type in _MAGIC_SIGNATURES:
        if data.startswith(signature):
            return media_type
    return None


def sanitize_filename(name: str | None) -> str:
    candidate = (name or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    candidate = re.sub(r'[\x00-\x1f"\\]', "_", candidate)
    if not candidate:
        return "receipt"
    return candidate[:255]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bucket(database: AsyncDatabase[Any]) -> AsyncGridFSBucket:
    return AsyncGridFSBucket(database, bucket_name=BUCKET_NAME)


async def store_receipt(
    database: AsyncDatabase[Any],
    *,
    filename: str,
    data: bytes,
    org_id: PydanticObjectId,
) -> PydanticObjectId:
    file_id = await _bucket(database).upload_from_stream(
        filename,
        BytesIO(data),
        metadata={"orgId": str(org_id)},
    )
    return PydanticObjectId(file_id)


async def load_receipt(
    database: AsyncDatabase[Any],
    gridfs_id: PydanticObjectId,
) -> bytes:
    stream = await _bucket(database).open_download_stream(gridfs_id)
    return await stream.read()
