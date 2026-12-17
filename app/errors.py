"""Application errors and HTTP error handlers."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.error_codes import ErrorCode

logger = logging.getLogger(__name__)


class AppError(Exception):
    code = ErrorCode.APPLICATION_ERROR
    status_code = 500
    public_message = "An application error occurred"


class OrbitCalculationError(AppError):
    code = ErrorCode.ORBIT_CALCULATION_ERROR
    status_code = 422
    public_message = "Could not calculate the orbit"


class DatabaseError(AppError):
    code = ErrorCode.DATABASE_ERROR
    status_code = 503
    public_message = "Database operation failed"


def error_response(
    status_code: int, code: ErrorCode, message: str, details: object = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details}},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        logger.warning("Application error %s: %s", exc.code, exc)
        return error_response(exc.status_code, exc.code, exc.public_message)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {"location": list(error["loc"]), "message": error["msg"]} for error in exc.errors()
        ]
        return error_response(422, ErrorCode.VALIDATION_ERROR, "Invalid request", details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        response = error_response(exc.status_code, ErrorCode.HTTP_ERROR, str(exc.detail))
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unexpected application error", exc_info=exc)
        return error_response(500, ErrorCode.INTERNAL_ERROR, "Internal server error")
