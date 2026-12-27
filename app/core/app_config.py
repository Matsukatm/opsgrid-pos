"""Application (non-database) configuration from environment variables."""
import os
from dataclasses import dataclass
from functools import lru_cache


def _bool(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() == "true"


def _list(name: str) -> tuple[str, ...]:
    return tuple(v.strip() for v in os.environ.get(name, "").split(",") if v.strip())


@dataclass(frozen=True)
class AppConfig:
    jwt_secret: str
    access_minutes: int
    refresh_days: int
    cookie_secure: bool
    cors_origins: tuple[str, ...]
    redis_url: str
    default_country_code: str
    trust_proxy: bool
    sms_provider: str
    at_username: str
    at_api_key: str
    at_sender_id: str
    at_base_url: str
    sms_webhook_token: str
    mpesa_base_url: str
    mpesa_consumer_key: str
    mpesa_consumer_secret: str
    mpesa_shortcode: str
    mpesa_passkey: str
    mpesa_transaction_type: str
    mpesa_callback_base_url: str
    mpesa_callback_token: str
    mpesa_allowed_ips: tuple[str, ...]
    mpesa_verify_with_query: bool
    s3_bucket: str
    s3_endpoint_url: str
    s3_region: str
    max_upload_bytes: int


@lru_cache(maxsize=1)
def config() -> AppConfig:
    env = os.environ.get
    secret = env("JWT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET must be set to at least 32 characters")
    origins = _list("CORS_ORIGINS")
    if "*" in origins:
        raise RuntimeError("CORS_ORIGINS must list explicit origins")
    return AppConfig(
        jwt_secret=secret,
        access_minutes=int(env("ACCESS_TOKEN_MINUTES", "15")),
        refresh_days=int(env("REFRESH_TOKEN_DAYS", "14")),
        cookie_secure=_bool("COOKIE_SECURE", "true"),
        cors_origins=origins,
        redis_url=env("REDIS_URL", "redis://127.0.0.1:6379/0"),
        default_country_code=env("DEFAULT_COUNTRY_CODE", "254"),
        trust_proxy=_bool("TRUST_PROXY", "false"),
        sms_provider=env("SMS_PROVIDER", "disabled"),
        at_username=env("AT_USERNAME", ""),
        at_api_key=env("AT_API_KEY", ""),
        at_sender_id=env("AT_SENDER_ID", ""),
        at_base_url=env("AT_BASE_URL", "https://api.africastalking.com"),
        sms_webhook_token=env("SMS_WEBHOOK_TOKEN", ""),
        mpesa_base_url=env("MPESA_BASE_URL", "https://sandbox.safaricom.co.ke"),
        mpesa_consumer_key=env("MPESA_CONSUMER_KEY", ""),
        mpesa_consumer_secret=env("MPESA_CONSUMER_SECRET", ""),
        mpesa_shortcode=env("MPESA_SHORTCODE", ""),
        mpesa_passkey=env("MPESA_PASSKEY", ""),
        mpesa_transaction_type=env("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline"),
        mpesa_callback_base_url=env("MPESA_CALLBACK_BASE_URL", "").rstrip("/"),
        mpesa_callback_token=env("MPESA_CALLBACK_TOKEN", ""),
        mpesa_allowed_ips=_list("MPESA_ALLOWED_IPS"),
        mpesa_verify_with_query=_bool("MPESA_VERIFY_WITH_QUERY", "true"),
        s3_bucket=env("S3_BUCKET", ""),
        s3_endpoint_url=env("S3_ENDPOINT_URL", ""),
        s3_region=env("S3_REGION", ""),
        max_upload_bytes=int(env("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))),
    )
