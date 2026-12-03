"""Small, reusable IGDB client with bounded recovery and safe error messages."""

import asyncio
import json
import math
import re
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.models import (
    Game,
    GamesPage,
    Image,
    Platform,
    PlatformsPage,
    SuggestionsPage,
    summarize_game,
)

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
API_URL = "https://api.igdb.com/v4"
IMAGE_URL = "https://images.igdb.com/igdb/image/upload"
IMAGE_FIELDS = "id,image_id,width,height"
PLATFORM_FIELDS = "id,name,slug,abbreviation," + ",".join(
    f"platform_logo.{part}" for part in IMAGE_FIELDS.split(",")
)
GAME_FIELDS = "id,name,slug," + ",".join(
    [f"platforms.{part}" for part in PLATFORM_FIELDS.split(",")]
    + [
        f"{kind}.{part}"
        for kind in ("cover", "artworks", "screenshots")
        for part in IMAGE_FIELDS.split(",")
    ]
)
SUGGESTION_FIELDS = "id,name,slug,platforms.id,platforms.name,cover.id,cover.image_id"


class IGDBError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 502,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.retry_after = retry_after


class RequestPacer:
    """One process: fewer than four starts/second and at most eight open requests."""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._clock = clock
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._next_start = 0.0
        self.slots = asyncio.Semaphore(8)

    async def wait(self) -> None:
        async with self._lock:
            delay = self._next_start - self._clock()
            if delay > 2:
                raise IGDBError(
                    "rate_limited",
                    "IGDB is temporarily rate limited.",
                    503,
                    retry_after=math.ceil(delay),
                )
            while self._next_start > self._clock():
                await self._sleep(self._next_start - self._clock())
            self._next_start = self._clock() + 0.26

    async def cooldown(self, seconds: float) -> None:
        async with self._lock:
            self._next_start = max(self._next_start, self._clock() + seconds)


def _invalid_response() -> IGDBError:
    return IGDBError("invalid_upstream_response", "IGDB returned invalid metadata.")


def _image(raw: Any, size: str) -> Image | None:
    if raw is None or raw == {}:
        return None
    if not isinstance(raw, dict):
        raise _invalid_response()
    image_id = raw.get("image_id")
    # An absent image is a normal metadata gap, not a broken game response.
    if not image_id:
        return None
    if not isinstance(image_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", image_id):
        raise _invalid_response()
    return Image(
        id=raw["id"],
        image_id=image_id,
        url=f"{IMAGE_URL}/t_{size}/{image_id}.jpg",
        thumbnail_url=f"{IMAGE_URL}/t_thumb/{image_id}.jpg",
        width=raw.get("width"),
        height=raw.get("height"),
    )


def _platform(raw: dict[str, Any]) -> Platform:
    return Platform(
        id=raw["id"],
        name=raw["name"],
        slug=raw.get("slug"),
        abbreviation=raw.get("abbreviation"),
        logo=_image(raw.get("platform_logo"), "logo_med"),
    )


def _game(raw: dict[str, Any]) -> Game:
    def images(kind: str) -> list[Image]:
        return [
            image
            for item in (raw.get(kind) or [])
            if (image := _image(item, "screenshot_big")) is not None
        ]

    return Game(
        id=raw["id"],
        name=raw["name"],
        slug=raw.get("slug"),
        platforms=[_platform(item) for item in (raw.get("platforms") or [])],
        cover=_image(raw.get("cover"), "cover_big"),
        artworks=images("artworks"),
        screenshots=images("screenshots"),
    )


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _retry_delay(response: httpx.Response) -> float:
    header = response.headers.get("Retry-After", "1")
    try:
        delay = float(header)
    except ValueError:
        try:
            when = parsedate_to_datetime(header)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            delay = (when - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            delay = 1.0
    return min(3600.0, max(0.26, delay)) if math.isfinite(delay) else 1.0


class IGDBClient:
    def __init__(
        self,
        http: httpx.AsyncClient,
        settings: Settings,
        pacer: RequestPacer | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http = http
        self._settings = settings
        self._pacer = pacer or RequestPacer()
        self._clock = clock
        self._token: str | None = None
        self._expires_at = 0.0
        self._token_lock = asyncio.Lock()

    async def _post(self, url: str, **kwargs: Any) -> httpx.Response:
        try:
            return await self._http.post(url, **kwargs)
        except httpx.TimeoutException:
            raise IGDBError(
                "upstream_timeout", "The game provider timed out.", 504
            ) from None
        except httpx.RequestError:
            raise IGDBError(
                "upstream_unavailable", "The game provider is unreachable."
            ) from None

    async def _access_token(self) -> str:
        if not self._settings.configured:
            raise IGDBError(
                "not_configured",
                "IGDB credentials are not configured on the backend.",
                503,
            )
        async with self._token_lock:
            if self._token and self._clock() < self._expires_at:
                return self._token
            response = await self._post(
                TOKEN_URL,
                data={
                    "client_id": self._settings.igdb_client_id,
                    "client_secret": self._settings.igdb_client_secret,
                    "grant_type": "client_credentials",
                },
            )
            if response.status_code in (400, 401, 403):
                raise IGDBError(
                    "authentication_failed", "IGDB authentication failed.", 503
                )
            if response.status_code != 200:
                raise IGDBError(
                    "upstream_unavailable", "Token service is unavailable.", 503
                )
            try:
                data = response.json()
                token = data["access_token"]
                expiry = data["expires_in"]
                if (
                    not isinstance(token, str)
                    or not re.fullmatch(r"[A-Za-z0-9._~-]+", token)
                    or not isinstance(expiry, int)
                    or isinstance(expiry, bool)
                    or expiry <= 0
                    or str(data["token_type"]).lower() != "bearer"
                ):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                raise IGDBError(
                    "invalid_upstream_response", "Token service returned invalid data."
                ) from None
            self._token = token
            self._expires_at = self._clock() + expiry - min(60, expiry * 0.1)
            return token

    async def _query(self, endpoint: str, query: str) -> list[dict[str, Any]]:
        renewed = False
        retried_rate_limit = False
        while True:
            token = await self._access_token()
            async with self._pacer.slots:
                await self._pacer.wait()
                response = await self._post(
                    f"{API_URL}/{endpoint}",
                    content=query.encode("utf-8"),
                    headers={
                        "Client-ID": self._settings.igdb_client_id,
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "text/plain",
                        "Accept": "application/json",
                    },
                )
            if response.status_code == 401 and not renewed:
                async with self._token_lock:
                    if self._token == token:
                        self._token = None
                        self._expires_at = 0
                renewed = True
                continue
            if response.status_code in (401, 403):
                raise IGDBError(
                    "authentication_failed", "IGDB authentication failed.", 503
                )
            if response.status_code == 429:
                delay = _retry_delay(response)
                await self._pacer.cooldown(delay)
                if not retried_rate_limit and delay <= 2:
                    retried_rate_limit = True
                    continue
                raise IGDBError(
                    "rate_limited",
                    "IGDB is temporarily rate limited.",
                    503,
                    retry_after=math.ceil(delay),
                )
            if response.status_code != 200:
                raise IGDBError(
                    "upstream_unavailable", "IGDB could not complete the request."
                )
            try:
                data = response.json()
                if not isinstance(data, list) or not all(
                    isinstance(row, dict) for row in data
                ):
                    raise ValueError
                return data
            except ValueError:
                raise _invalid_response() from None

    async def check_health(self) -> None:
        rows = await self._query("games", "fields id; limit 1;")
        if any(type(row.get("id")) is not int or row["id"] <= 0 for row in rows):
            raise _invalid_response()

    async def search_games(
        self,
        search: str,
        platform_id: int | None,
        limit: int,
        offset: int,
    ) -> GamesPage:
        query = f"search {_literal(search)}; fields {GAME_FIELDS}; "
        if platform_id is not None:
            query += f"where platforms = ({platform_id}); "
        query += f"limit {limit + 1}; offset {offset};"
        rows = await self._query("games", query)
        try:
            return GamesPage(
                items=[_game(row) for row in rows[:limit]],
                limit=limit,
                offset=offset,
                has_more=len(rows) > limit,
            )
        except (ValidationError, KeyError, TypeError, AttributeError):
            raise _invalid_response() from None

    async def search_suggestions(
        self,
        search: str,
        platform_id: int | None,
        limit: int,
        offset: int,
    ) -> SuggestionsPage:
        query = f"search {_literal(search)}; fields {SUGGESTION_FIELDS}; "
        if platform_id is not None:
            query += f"where platforms = ({platform_id}); "
        query += f"limit {limit + 1}; offset {offset};"
        rows = await self._query("games", query)
        try:
            return SuggestionsPage(
                items=[summarize_game(_game(row)) for row in rows[:limit]],
                limit=limit,
                offset=offset,
                has_more=len(rows) > limit,
            )
        except (ValidationError, KeyError, TypeError, AttributeError):
            raise _invalid_response() from None

    async def get_game(self, game_id: int) -> Game | None:
        rows = await self._query(
            "games", f"fields {GAME_FIELDS}; where id = {game_id}; limit 1;"
        )
        if not rows:
            return None
        try:
            game = _game(rows[0])
            if game.id != game_id:
                raise _invalid_response()
            return game
        except (ValidationError, KeyError, TypeError, AttributeError):
            raise _invalid_response() from None

    async def list_platforms(
        self, search: str | None, limit: int, offset: int
    ) -> PlatformsPage:
        query = f"fields {PLATFORM_FIELDS}; sort name asc; "
        if search:
            query += f"where name ~ *{_literal(search)}*; "
        query += f"limit {limit + 1}; offset {offset};"
        rows = await self._query("platforms", query)
        try:
            return PlatformsPage(
                items=[_platform(row) for row in rows[:limit]],
                limit=limit,
                offset=offset,
                has_more=len(rows) > limit,
            )
        except (ValidationError, KeyError, TypeError, AttributeError):
            raise _invalid_response() from None
