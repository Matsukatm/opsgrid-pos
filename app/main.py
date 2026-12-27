"""FastAPI application."""
import logging
import re
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import (auth, carpet, carwash, configuration, customers, finance, fulfilment,
                     operations, pickup, public, webhooks)
from app.api.common import client_ip
from app.core import context
from app.core.app_config import config
from app.core.errors import error_response, register_error_handlers
from app.db.session import session_factory

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("pos")

ROUTERS = (
    auth.auth, auth.users, configuration.config_router, configuration.catalogue,
    customers.customers, customers.files, pickup.pickups, pickup.dispatches, carpet.orders,
    carpet.items, carpet.quotations, carpet.storage_api, fulfilment.deliveries,
    fulfilment.release_api, finance.invoices, finance.pay, finance.mpesa, carwash.vehicles_api,
    carwash.bookings, carwash.jobs, public.public, operations.messages, operations.reports,
    operations.audit_api, webhooks.webhooks,
)


def _safe_path(path: str) -> str:
    """Never log webhook secrets."""
    return re.sub(r"/(callback|sms)/[^/]+", r"/\1/***", path)


def create_app() -> FastAPI:
    cfg = config()
    app = FastAPI(title="Modular POS API", version="1.0.0")

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = uuid.uuid4().hex
        context.request_id_var.set(request_id)
        context.client_ip_var.set(client_ip(request))
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers.setdefault("Cache-Control", "no-store")
        log.info("%s %s %s id=%s", request.method, _safe_path(request.url.path),
                 response.status_code, request_id)
        return response

    app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins),
                       allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "X-Requested-With",
                                      "X-Phone-Token"])
    register_error_handlers(app)
    for item in ROUTERS:
        app.include_router(item, prefix="/api/v1")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        try:
            with session_factory()() as session:
                session.execute(text("SELECT 1"))
        except Exception:
            log.exception("readiness check failed")
            return error_response(503, "not_ready", "Database unavailable")
        return {"status": "ready"}

    return app


app = create_app()
