"""Application lifecycle and safe provider error translation."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.catalog import Catalog
from app.config import Settings, load_settings
from app.igdb_client import IGDBClient, IGDBError
from app.routes import router
from app.storage import LibraryError, Storage, StorageError


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    database_path: Path | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        configuration = settings or load_settings()
        storage = await asyncio.to_thread(
            Storage, database_path or configuration.database_path
        )
        application.state.storage = storage
        async with httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(10.0),
            limits=httpx.Limits(max_connections=8, max_keepalive_connections=8),
            follow_redirects=False,
        ) as http:
            application.state.igdb_client = IGDBClient(http, configuration)
            application.state.catalog = Catalog(application.state.igdb_client, storage)
            yield

    application = FastAPI(title="EncycloMEdia", lifespan=lifespan)

    @application.exception_handler(IGDBError)
    async def provider_error(request: Request, error: IGDBError) -> JSONResponse:
        status = 503 if request.url.path == "/health" else error.status_code
        headers = {"Cache-Control": "no-store"}
        if error.retry_after is not None:
            headers["Retry-After"] = str(error.retry_after)
        return JSONResponse(
            status_code=status,
            content={"detail": {"code": error.code, "message": str(error)}},
            headers=headers,
        )

    application.include_router(router)

    @application.exception_handler(StorageError)
    async def storage_error(request: Request, error: StorageError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": {"code": "storage_unavailable", "message": str(error)}},
            headers={"Cache-Control": "no-store"},
        )

    @application.exception_handler(LibraryError)
    async def library_error(request: Request, error: LibraryError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={
                "detail": {
                    "code": "library_conflict"
                    if error.status_code == 409
                    else "invalid_library_entry",
                    "message": str(error),
                }
            },
            headers={"Cache-Control": "no-store"},
        )

    return application


app = create_app()
