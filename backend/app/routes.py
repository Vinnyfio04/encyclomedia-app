"""Read-only game discovery endpoints; personal library persistence is separate."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response

from app.catalog import Catalog
from app.igdb_client import IGDBClient
from app.models import (
    Game,
    GamesPage,
    Health,
    LibraryCreate,
    LibraryEntry,
    LibraryPage,
    PlatformsPage,
    SearchText,
    SuggestionsPage,
)

router = APIRouter()


def client(request: Request) -> IGDBClient:
    return request.app.state.igdb_client


def catalog(request: Request) -> Catalog:
    return request.app.state.catalog


def cache_headers(response: Response, result):
    response.headers["X-Cache"] = result.status
    response.headers["X-Cache-Age"] = str(result.age)
    response.headers["Cache-Control"] = "no-store"
    return result.value


Provider = Annotated[IGDBClient, Depends(client)]
CatalogService = Annotated[Catalog, Depends(catalog)]
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=10000)]


@router.get("/health", response_model=Health, tags=["health"])
async def health(provider: Provider, response: Response) -> Health:
    """Return 200 only after a successful authenticated IGDB data request."""
    await provider.check_health()
    response.headers["Cache-Control"] = "no-store"
    return Health()


@router.get("/games", response_model=GamesPage, tags=["games"])
async def games(
    service: CatalogService,
    response: Response,
    search: Annotated[SearchText, Query()],
    platform_id: Annotated[int | None, Query(ge=1, le=2**31 - 1)] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> GamesPage:
    """Search names, optionally filter one platform; return all supported platforms."""
    return cache_headers(
        response, await service.page("games", search, platform_id, limit, offset)
    )


@router.get("/games/suggestions", response_model=SuggestionsPage, tags=["games"])
async def suggestions(
    service: CatalogService,
    response: Response,
    search: Annotated[SearchText, Query(min_length=2)],
    platform_id: Annotated[int | None, Query(ge=1, le=2**31 - 1)] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
    offset: Offset = 0,
) -> SuggestionsPage:
    """Lightweight names, platforms and small covers for dynamic add-game search."""
    return cache_headers(
        response, await service.page("suggestions", search, platform_id, limit, offset)
    )


@router.get("/games/{game_id}", response_model=Game, tags=["games"])
async def game(
    service: CatalogService,
    response: Response,
    game_id: Annotated[int, Path(ge=1, le=2**31 - 1)],
) -> Game:
    """Retrieve a game by its stable IGDB ID."""
    result = cache_headers(response, await service.game(game_id))
    if result is None:
        raise HTTPException(
            404, detail={"code": "game_not_found", "message": "Game not found."}
        )
    return result


@router.get("/platforms", response_model=PlatformsPage, tags=["platforms"])
async def platforms(
    service: CatalogService,
    response: Response,
    search: Annotated[SearchText | None, Query()] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> PlatformsPage:
    """List IGDB platforms or search by case-insensitive name substring."""
    return cache_headers(
        response, await service.page("platforms", search, None, limit, offset)
    )


@router.post("/library", response_model=LibraryEntry, status_code=201, tags=["library"])
async def add_library(
    service: CatalogService, response: Response, entry: LibraryCreate
) -> LibraryEntry:
    """Save an IGDB selection or a manual title without modifying provider data."""
    result = await service.add_library(entry)
    response.headers["Location"] = f"/library/{result.id}"
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/library", response_model=LibraryPage, tags=["library"])
async def library(
    service: CatalogService,
    response: Response,
    search: Annotated[SearchText | None, Query()] = None,
    platform_id: Annotated[int | None, Query(ge=1, le=2**31 - 1)] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> LibraryPage:
    """Read saved entries locally; newest first, with played-platform/name filters."""
    response.headers["Cache-Control"] = "no-store"
    return await asyncio.to_thread(
        service.storage.list_library, search, platform_id, limit, offset
    )


@router.get("/library/{entry_id}", response_model=LibraryEntry, tags=["library"])
async def library_entry(
    service: CatalogService,
    response: Response,
    entry_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
) -> LibraryEntry:
    response.headers["Cache-Control"] = "no-store"
    result = await asyncio.to_thread(service.storage.get_library_entry, entry_id)
    if result is None:
        raise HTTPException(
            404,
            detail={
                "code": "library_entry_not_found",
                "message": "Library entry not found.",
            },
        )
    return result
