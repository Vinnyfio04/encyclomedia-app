"""Persistent cache policy and library coordination, separate from HTTP/provider code."""

import asyncio
import json
from dataclasses import dataclass
from typing import Generic, TypeVar
from weakref import WeakValueDictionary

from app.igdb_client import IGDBClient, IGDBError
from app.models import LibraryCreate
from app.storage import LibraryError, Storage

T = TypeVar("T")


@dataclass(frozen=True)
class CacheResult(Generic[T]):
    value: T
    status: str
    age: int = 0


class Catalog:
    def __init__(self, provider: IGDBClient, storage: Storage):
        self.provider = provider
        self.storage = storage
        # Waiting callers hold a strong reference; completed query locks are released.
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    def _lock(self, key: str) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    def _result(self, cached, status="HIT"):
        return CacheResult(
            cached.value, status, max(0, int(self.storage.clock() - cached.cached_at))
        )

    async def page(
        self,
        kind: str,
        search: str | None,
        platform_id: int | None,
        limit: int,
        offset: int,
    ):
        key = json.dumps(
            [
                1,
                kind,
                search.strip().casefold() if search else None,
                platform_id,
                limit,
                offset,
            ],
            separators=(",", ":"),
        )
        cached = await asyncio.to_thread(
            self.storage.get_page, key, kind, limit, offset
        )
        if cached and cached.expires_at > self.storage.clock():
            return self._result(cached)
        async with self._lock(key):
            cached = await asyncio.to_thread(
                self.storage.get_page, key, kind, limit, offset
            )
            if cached and cached.expires_at > self.storage.clock():
                return self._result(cached)
            try:
                if kind == "platforms":
                    page = await self.provider.list_platforms(search, limit, offset)
                elif kind == "suggestions":
                    page = await self.provider.search_suggestions(
                        search, platform_id, limit, offset
                    )
                else:
                    page = await self.provider.search_games(
                        search, platform_id, limit, offset
                    )
            except IGDBError:
                if cached and cached.value.items:
                    return self._result(cached, "STALE")
                raise
            await asyncio.to_thread(self.storage.put_page, key, kind, page)
            return CacheResult(page, "MISS")

    async def game(self, game_id: int):
        cached = await asyncio.to_thread(self.storage.get_detail, game_id)
        if cached and cached.expires_at > self.storage.clock():
            return self._result(cached)
        async with self._lock(f"detail:{game_id}"):
            cached = await asyncio.to_thread(self.storage.get_detail, game_id)
            if cached and cached.expires_at > self.storage.clock():
                return self._result(cached)
            try:
                game = await self.provider.get_game(game_id)
            except IGDBError:
                if cached:
                    return self._result(cached, "STALE")
                raise
            if game:
                await asyncio.to_thread(self.storage.put_game, game)
            return CacheResult(game, "MISS")

    async def add_library(self, entry: LibraryCreate):
        if entry.igdb_id is not None and not await asyncio.to_thread(
            self.storage.has_game, entry.igdb_id
        ):
            game = (await self.game(entry.igdb_id)).value
            if game is None:
                raise LibraryError("Game not found.", 404)
        return await asyncio.to_thread(self.storage.add_library, entry)
