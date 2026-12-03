"""Persistent cache and personal-library behavior, using isolated project scratch DBs."""

import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import asynccontextmanager, closing
from pathlib import Path

import httpx
from test_igdb import GAME, SETTINGS, Clock, Provider

from app.config import Settings
from app.igdb_client import RequestPacer
from app.main import create_app
from app.models import LibraryCreate
from app.storage import Storage, StorageError


class PersistenceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[2] / ".scratch"
        scratch.mkdir(exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "cache.db"
        self.provider = Provider()
        self.clock = Clock()
        self.clock.now = 1700000000

    @asynccontextmanager
    async def app(self, settings=SETTINGS):
        app = create_app(settings, httpx.MockTransport(self.provider), self.database)
        async with app.router.lifespan_context(app):
            app.state.storage.clock = self.clock
            app.state.igdb_client._pacer = RequestPacer(self.clock, self.clock.sleep)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url="http://test"
            ) as client:
                yield client, app

    def provider_requests(self):
        return [r for r in self.provider.requests if r.url.host == "api.igdb.com"]

    async def test_search_cache_survives_restart_without_credentials(self):
        async with self.app() as (client, _):
            first = await client.get("/games", params={"search": "Example"})
            self.assertEqual(first.headers["x-cache"], "MISS")
        self.provider.requests.clear()
        async with self.app(Settings()) as (client, _):
            cached = await client.get("/games", params={"search": "  EXAMPLE  "})
            self.assertEqual(cached.status_code, 200)
            self.assertEqual(cached.headers["x-cache"], "HIT")
            self.assertEqual(first.json(), cached.json())
            self.assertFalse(self.provider.requests)
            self.assertEqual((await client.get("/health")).status_code, 503)

    async def test_suggestions_are_lean_and_do_not_mark_details_as_loaded(self):
        async with self.app() as (client, _):
            response = await client.get(
                "/games/suggestions", params={"search": "Example"}
            )
            self.assertEqual(response.status_code, 200)
            card = response.json()["items"][0]
            self.assertNotIn("screenshots", card)
            self.assertNotIn("artworks", card)
            self.assertNotIn("logo", card["platforms"][0])
            self.assertIn("/t_cover_small/", card["cover"]["url"])
            query = self.provider_requests()[0].content.decode()
            self.assertNotIn("screenshots", query)
            self.assertNotIn("artworks", query)
            self.assertNotIn("platform_logo", query)
            detail = await client.get("/games/1")
            self.assertEqual(detail.headers["x-cache"], "MISS")
            self.assertTrue(detail.json()["screenshots"])
            repeated = await client.get("/games/1")
            self.assertEqual(repeated.headers["x-cache"], "HIT")
            self.assertEqual(len(self.provider_requests()), 2)

    async def test_lean_refresh_preserves_full_details(self):
        async with self.app() as (client, _):
            full = (await client.get("/games/1")).json()
            await client.get("/games/suggestions", params={"search": "Example"})
            repeated = await client.get("/games/1")
            self.assertEqual(repeated.headers["x-cache"], "HIT")
            self.assertEqual(repeated.json(), full)

    async def test_cache_key_separates_kind_platform_limit_and_offset(self):
        async with self.app() as (client, _):
            for params in [
                {"search": "Example", "platform_id": 130},
                {"search": "Example", "platform_id": 999},
                {"search": "Example", "limit": 1},
                {"search": "Example", "offset": 1},
            ]:
                self.assertEqual(
                    (await client.get("/games", params=params)).headers["x-cache"],
                    "MISS",
                )
            await client.get("/games/suggestions", params={"search": "Example"})
            self.assertEqual(len(self.provider_requests()), 5)

    async def test_search_expiry_refresh_and_negative_cache_expiry(self):
        async with self.app() as (client, _):
            self.provider.game_responses = [httpx.Response(200, json=[])]
            self.assertFalse(
                (await client.get("/games", params={"search": "Missing"})).json()[
                    "items"
                ]
            )
            self.assertEqual(
                (await client.get("/games", params={"search": "Missing"})).headers[
                    "x-cache"
                ],
                "HIT",
            )
            self.clock.now += 61
            refreshed = await client.get("/games", params={"search": "Missing"})
            self.assertEqual(refreshed.headers["x-cache"], "MISS")
            self.assertTrue(refreshed.json()["items"])
            self.clock.now += 601
            self.assertEqual(
                (await client.get("/games", params={"search": "Missing"})).headers[
                    "x-cache"
                ],
                "MISS",
            )
            self.assertEqual(len(self.provider_requests()), 3)

    async def test_stale_search_fallback_is_labeled_and_bounded(self):
        async with self.app() as (client, _):
            await client.get("/games", params={"search": "Example"})
            self.clock.now += 601
            self.provider.game_responses = [httpx.Response(503)]
            stale = await client.get("/games", params={"search": "Example"})
            self.assertEqual(stale.headers["x-cache"], "STALE")
            self.assertGreaterEqual(int(stale.headers["x-cache-age"]), 601)
            self.clock.now += 86401
            self.provider.game_responses = [httpx.Response(503)]
            self.assertEqual(
                (await client.get("/games", params={"search": "Example"})).status_code,
                502,
            )

    async def test_expired_empty_results_do_not_hide_provider_outage(self):
        async with self.app() as (client, _):
            self.provider.game_responses = [httpx.Response(200, json=[])]
            await client.get("/games", params={"search": "Missing"})
            self.clock.now += 61
            self.provider.game_responses = [httpx.Response(503)]
            self.assertEqual(
                (await client.get("/games", params={"search": "Missing"})).status_code,
                502,
            )

    async def test_detail_seven_day_expiry_and_stale_fallback(self):
        async with self.app() as (client, _):
            await client.get("/games/1")
            self.clock.now += 604799
            self.assertEqual((await client.get("/games/1")).headers["x-cache"], "HIT")
            self.clock.now += 2
            self.provider.game_responses = [httpx.Response(503)]
            self.assertEqual((await client.get("/games/1")).headers["x-cache"], "STALE")
            self.assertEqual((await client.get("/games/1")).headers["x-cache"], "MISS")
            self.assertEqual(len(self.provider_requests()), 3)

    async def test_concurrent_identical_searches_share_one_fetch(self):
        async with self.app() as (client, _):
            responses = await asyncio.gather(
                *(
                    client.get("/games/suggestions", params={"search": "Example"})
                    for _ in range(8)
                )
            )
            self.assertTrue(all(r.status_code == 200 for r in responses))
            self.assertEqual(len(self.provider_requests()), 1)
            self.assertEqual(sum(r.headers["x-cache"] == "MISS" for r in responses), 1)

    async def test_health_is_never_answered_from_cache(self):
        async with self.app() as (client, _):
            await client.get("/games/1")
            await client.get("/health")
            await client.get("/health")
            self.assertEqual(len(self.provider_requests()), 3)

    async def test_platform_pages_are_persistent_and_suggestions_validate(self):
        async with self.app() as (client, _):
            self.assertEqual(
                (await client.get("/platforms", params={"search": "Switch"})).headers[
                    "x-cache"
                ],
                "MISS",
            )
            self.assertEqual(
                (await client.get("/platforms", params={"search": "switch"})).headers[
                    "x-cache"
                ],
                "HIT",
            )
            for params in [
                {"search": "x"},
                {"search": " x "},
                {"search": "Example", "limit": 21},
            ]:
                self.assertEqual(
                    (await client.get("/games/suggestions", params=params)).status_code,
                    422,
                )

    async def test_manual_library_pagination_and_offline_restart(self):
        async with self.app(Settings()) as (client, _):
            empty = await client.get("/library")
            self.assertEqual(empty.json()["total"], 0)
            for index in range(5):
                result = await client.post(
                    "/library",
                    json={
                        "name": f"Manual {index}",
                        "platform_name": "Retro Console",
                        "playtime_minutes": index * 60,
                    },
                )
                self.assertEqual(result.status_code, 201)
                self.assertEqual(result.headers["location"], f"/library/{index + 1}")
            first = (await client.get("/library", params={"limit": 2})).json()
            second = (
                await client.get("/library", params={"limit": 2, "offset": 2})
            ).json()
            self.assertEqual([e["id"] for e in first["items"]], [5, 4])
            self.assertEqual([e["id"] for e in second["items"]], [3, 2])
            self.assertEqual(first["total"], 5)
            self.assertTrue(first["has_more"])
            self.assertFalse(
                (await client.get("/library", params={"offset": 5})).json()["has_more"]
            )
        async with self.app(Settings()) as (client, _):
            entry = await client.get("/library/5")
            self.assertEqual(entry.json()["playtime_minutes"], 240)
            self.assertIsNone(entry.json()["game"]["id"])
            self.assertEqual((await client.get("/library/999")).status_code, 404)
        self.assertFalse(self.provider.requests)

    async def test_library_selection_uses_cached_metadata_and_rejects_duplicates(self):
        async with self.app() as (client, _):
            await client.get("/games/suggestions", params={"search": "Example"})
            before = len(self.provider.requests)
            first = await client.post(
                "/library",
                json={"igdb_id": 1, "played_platform_id": 130, "playtime_minutes": 120},
            )
            self.assertEqual(first.status_code, 201)
            self.assertEqual(len(self.provider.requests), before)
            self.assertEqual(first.json()["played_platform"]["name"], "Nintendo Switch")
            duplicate = await client.post(
                "/library", json={"igdb_id": 1, "played_platform_id": 130}
            )
            self.assertEqual(duplicate.status_code, 409)
            self.assertEqual(
                (
                    await client.post(
                        "/library", json={"igdb_id": 1, "played_platform_id": 999}
                    )
                ).status_code,
                201,
            )
            filtered = (
                await client.get("/library", params={"platform_id": 130})
            ).json()
            self.assertEqual(filtered["total"], 1)
            self.assertEqual(filtered["items"][0]["playtime_minutes"], 120)
            self.assertEqual(
                (
                    await client.post(
                        "/library", json={"igdb_id": 1, "played_platform_id": 2}
                    )
                ).status_code,
                422,
            )

    async def test_metadata_refresh_does_not_overwrite_personal_playtime(self):
        async with self.app() as (client, _):
            await client.post(
                "/library",
                json={"igdb_id": 1, "played_platform_id": 130, "playtime_minutes": 321},
            )
            self.clock.now += 604801
            self.provider.game_responses = [
                httpx.Response(200, json=[{**GAME, "name": "Updated Metadata"}])
            ]
            await client.get("/games/1")
            saved = (await client.get("/library")).json()["items"][0]
            self.assertEqual(saved["game"]["name"], "Updated Metadata")
            self.assertEqual(saved["playtime_minutes"], 321)

    async def test_unknown_selection_hydrates_and_missing_game_is_not_saved(self):
        async with self.app() as (client, _):
            result = await client.post("/library", json={"igdb_id": 1})
            self.assertEqual(result.status_code, 201)
            self.assertEqual(len(self.provider_requests()), 1)
            self.provider.game_responses = [httpx.Response(200, json=[])]
            self.assertEqual(
                (await client.post("/library", json={"igdb_id": 2})).status_code, 404
            )
            self.assertEqual((await client.get("/library")).json()["total"], 1)

    async def test_library_name_filter_escapes_wildcards_and_handles_unicode(self):
        async with self.app(Settings()) as (client, _):
            await client.post("/library", json={"name": "Café 100%_done"})
            await client.post("/library", json={"name": "Another Game"})
            for term in ["CAFÉ", "%_done", "' OR 1=1 --"]:
                results = (await client.get("/library", params={"search": term})).json()
                self.assertEqual(results["total"], 0 if term.startswith("'") else 1)

    async def test_library_input_validation_and_manual_cached_platform(self):
        async with self.app() as (client, _):
            await client.get("/platforms")
            result = await client.post(
                "/library", json={"name": "Offline manual", "played_platform_id": 130}
            )
            self.assertEqual(result.status_code, 201)
            self.assertEqual(result.json()["played_platform"]["id"], 130)
            for body in [
                {},
                {"name": "x", "igdb_id": 1},
                {"name": " "},
                {"name": "x", "playtime_minutes": -1},
                {"name": "x", "playtime_minutes": True},
                {"igdb_id": 1, "platform_name": "ambiguous"},
                {"name": "x", "extra": "unexpected"},
                {"name": "x", "played_platform_id": 9999},
            ]:
                self.assertEqual(
                    (await client.post("/library", json=body)).status_code, 422
                )
            for params in [{"limit": 51}, {"offset": -1}, {"platform_id": 2**80}]:
                self.assertEqual(
                    (await client.get("/library", params=params)).status_code, 422
                )

    async def test_database_foreign_keys_version_and_no_wal(self):
        async with self.app() as (_, app):
            await asyncio.to_thread(
                app.state.storage.add_library, LibraryCreate(name="Local")
            )
            with app.state.storage.connection() as db:
                self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            with self.assertRaises(StorageError):
                with app.state.storage.connection() as db:
                    db.execute("INSERT INTO game_platforms VALUES (123,456)")
            with closing(sqlite3.connect(self.database)) as db:
                self.assertEqual(
                    db.execute("PRAGMA journal_mode").fetchone()[0], "delete"
                )
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
                self.assertEqual(
                    db.execute("PRAGMA integrity_check").fetchone()[0], "ok"
                )
        self.assertFalse(Path(str(self.database) + "-wal").exists())
        with closing(sqlite3.connect(self.database)) as db:
            db.execute("PRAGMA user_version=99")
        with self.assertRaises(StorageError):
            Storage(self.database)

    async def test_expired_search_rows_are_pruned_without_library_loss(self):
        async with self.app() as (client, _):
            await client.get("/games", params={"search": "Example"})
            await client.post("/library", json={"igdb_id": 1})
            self.clock.now += 90000
            await client.get("/platforms")
            self.assertEqual((await client.get("/library")).json()["total"], 1)
            with closing(sqlite3.connect(self.database)) as db:
                self.assertEqual(
                    db.execute(
                        "SELECT count(*) FROM search_cache WHERE kind='games'"
                    ).fetchone()[0],
                    0,
                )


if __name__ == "__main__":
    unittest.main()
