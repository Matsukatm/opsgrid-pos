"""One error shape for every failure: {"error": {"code", "message", "request_id"}}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm.exc import StaleDataError

from app.core.context import request_id_var
from app.services.common import ConfigurationError, DomainError

log = logging.getLogger("pos")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def error_response(status: int, code: str, message: str, details=None) -> JSONResponse:
    body = {"code": code, "message": message, "request_id": request_id_var.get()}
    if details:
        body["details"] = details
    return JSONResponse({"error": body}, status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, exc: ApiError):
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(ConfigurationError)
    async def _configuration(_: Request, exc: ConfigurationError):
        return error_response(409, "configuration_required", str(exc))

    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError):
        return error_response(422, "business_rule", str(exc))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()]
        return error_response(422, "validation", "Invalid request", details)

    @app.exception_handler(IntegrityError)
    async def _integrity(_: Request, exc: IntegrityError):
        log.warning("integrity error: %s", exc.orig)
        return error_response(409, "conflict", "The record conflicts with existing data")

    @app.exception_handler(StaleDataError)
    async def _stale(_: Request, __: StaleDataError):
        return error_response(409, "stale", "The record changed; reload and retry")

    @app.exception_handler(OperationalError)
    async def _operational(_: Request, exc: OperationalError):
        number = getattr(exc.orig, "args", [None])[0]
        if number in (1205, 1213):
            return error_response(503, "retry", "The database was busy; retry the request")
        log.error("database error", exc_info=exc)
        return error_response(503, "database_unavailable", "Database unavailable")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        log.error("unhandled error request_id=%s", request_id_var.get(), exc_info=exc)
        return error_response(500, "internal", "Unexpected error")
