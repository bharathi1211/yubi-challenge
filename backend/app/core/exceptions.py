"""Domain exceptions and FastAPI error handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.db.session import DatabaseNotConfiguredError


class ResourceNotFoundError(Exception):
    """Raised when a requested database record does not exist."""


class ConflictError(Exception):
    """Raised when a unique constraint or domain conflict occurs."""


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON exception handlers to the FastAPI application."""

    @app.exception_handler(DatabaseNotConfiguredError)
    async def handle_db_not_configured(
        _request: Request, exc: DatabaseNotConfiguredError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc), "code": "database_not_configured"},
        )

    @app.exception_handler(ResourceNotFoundError)
    async def handle_not_found(
        _request: Request, exc: ResourceNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": str(exc), "code": "not_found"},
        )

    @app.exception_handler(ConflictError)
    async def handle_conflict(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": str(exc), "code": "conflict"},
        )

    @app.exception_handler(ValueError)
    async def handle_value_error(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc), "code": "validation_error"},
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(
        _request: Request, _exc: IntegrityError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "detail": "Database integrity constraint violated (duplicate identifier or invalid reference).",
                "code": "integrity_error",
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(
        _request: Request, _exc: SQLAlchemyError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Database operation failed. Verify PostgreSQL/Supabase connectivity and migrations.",
                "code": "database_error",
            },
        )
