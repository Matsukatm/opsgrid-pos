"""Private S3-compatible object storage with short-lived signed URLs."""
import hashlib
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.app_config import config
from app.services.common import DomainError

URL_SECONDS = 300


@lru_cache(maxsize=1)
def _client():
    cfg = config()
    if not cfg.s3_bucket:
        raise DomainError("Object storage is not configured")
    return boto3.client("s3", endpoint_url=cfg.s3_endpoint_url or None,
                        region_name=cfg.s3_region or None,
                        config=Config(signature_version="s3v4"))


def upload_url(key: str, mime: str, size: int) -> str:
    client = _client()
    return client.generate_presigned_url(
        "put_object", ExpiresIn=URL_SECONDS,
        Params={"Bucket": config().s3_bucket, "Key": key, "ContentType": mime,
                "ContentLength": size})


def download_url(key: str) -> str:
    client = _client()
    return client.generate_presigned_url(
        "get_object", ExpiresIn=URL_SECONDS,
        Params={"Bucket": config().s3_bucket, "Key": key})


def inspect_object(key: str) -> tuple[int, str, str, bytes]:
    """(size, content type, sha256, first bytes). Reads at most the upload limit."""
    cfg = config()
    try:
        obj = _client().get_object(Bucket=cfg.s3_bucket, Key=key)
        size = obj["ContentLength"]
        if size > cfg.max_upload_bytes:
            raise DomainError("File is too large")
        data = obj["Body"].read()
    except (BotoCoreError, ClientError) as exc:
        raise DomainError("Uploaded object was not found") from exc
    return size, obj.get("ContentType", ""), hashlib.sha256(data).hexdigest(), data[:16]
