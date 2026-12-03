"""Deterministic endpoint/provider tests. All credentials here are fake fixtures."""

import asyncio
import json
import os
import tempfile
import unittest
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx

from app.config import Settings, load_settings
from app.igdb_client import IGDBClient, IGDBError, RequestPacer
from app.main import create_app

SETTINGS = Settings("example-client", "example-secret")
PLATFORM = {"id": 130, "name": "Nintendo Switch", "slug": "switch"}
GAME = {
    "id": 1,
    "name": "Example Game",
    "slug": "example-game",
    "platforms": [PLATFORM, {"id": 999, "name": "Example Console"}],
    "cover": {"id": 2, "image_id": "co_example", "width": 264, "height": 374},
    "artworks": [{"id": 3, "image_id": "ar_example"}],
    "screenshots": [{"id": 4, "image_id": "sc_example"}],
}


class Clock:
    def __init__(self):
        self.now = 0.0
        self.waits = []

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


class Provider:
    def __init__(self):
        self.requests = []
        self.tokens = 0
        self.game_responses = []
        self.token_response = None

    async def __call__(self, request):
        self.requests.append(request)
        if request.url.host == "id.twitch.tv":
            self.tokens += 1
            if self.token_response is not None:
                return self.token_response
            return httpx.Response(
                200,
                json={
                    "access_token": f"example-token-{self.tokens}",
                    "expires_in": 3600,
                    "token_type": "bearer",
                },
            )
        if request.url.path.endswith("/platforms"):
            return httpx.Response(200, json=[PLATFORM])
        if self.game_responses:
            result = self.game_responses.pop(0)
            if isinstance(result, Exception):
                raise result
            return result
        return httpx.Response(200, json=[GAME])


@asynccontextmanager
async def endpoint_client(provider, settings=SETTINGS):
    scratch = Path(__file__).resolve().parents[2] / ".scratch"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        app = create_app(
            settings, httpx.MockTransport(provider), Path(directory) / "test.db"
        )
        async with app.router.lifespan_context(app):
            clock = Clock()
            app.state.igdb_client._pacer = RequestPacer(clock, clock.sleep)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                yield client, app


class EndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_checks_real_provider_access_and_reuses_token(self):
        provider = Provider()
        async with endpoint_client(provider) as (client, _):
            first = await client.get("/health")
            second = await client.get("/health")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(
            first.json(), {"status": "ok", "provider": "igdb", "authenticated": True}
        )
        self.assertEqual(first.headers["cache-control"], "no-store")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(provider.tokens, 1)
        requests = [r for r in provider.requests if r.url.host == "api.igdb.com"]
        self.assertEqual(len(requests), 2)
        self.assertTrue(all(r.content == b"fields id; limit 1;" for r in requests))
        auth = provider.requests[0]
        self.assertEqual(auth.url.query, b"")
        self.assertEqual(
            parse_qs(auth.content.decode())["client_secret"], ["example-secret"]
        )

    async def test_missing_credentials_is_unhealthy_without_network(self):
        provider = Provider()
        async with endpoint_client(provider, Settings()) as (client, _):
            response = await client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "not_configured")
        self.assertFalse(provider.requests)

    async def test_bad_credentials_is_unhealthy_and_does_not_leak(self):
        provider = Provider()
        provider.token_response = httpx.Response(
            400, json={"message": "example-secret"}
        )
        async with endpoint_client(provider) as (client, _):
            response = await client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "authentication_failed")
        self.assertNotIn("example-secret", response.text)
        self.assertNotIn("access_token", response.text)

    async def test_health_rejects_invalid_provider_metadata(self):
        provider = Provider()
        provider.game_responses = [httpx.Response(200, json=[{"error": "invalid"}])]
        async with endpoint_client(provider) as (client, _):
            response = await client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "invalid_upstream_response")

    async def test_search_filter_images_and_pagination(self):
        provider = Provider()
        provider.game_responses = [httpx.Response(200, json=[GAME, {**GAME, "id": 5}])]
        async with endpoint_client(provider) as (client, _):
            response = await client.get(
                "/games",
                params={
                    "search": "  Example  ",
                    "platform_id": 130,
                    "limit": 1,
                    "offset": 2,
                },
            )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["has_more"])
        self.assertEqual((body["limit"], body["offset"], len(body["items"])), (1, 2, 1))
        game = body["items"][0]
        self.assertEqual([p["id"] for p in game["platforms"]], [130, 999])
        self.assertIn("/t_cover_big/", game["cover"]["url"])
        self.assertIn("/t_thumb/", game["cover"]["thumbnail_url"])
        self.assertIn("/t_screenshot_big/", game["artworks"][0]["url"])
        self.assertTrue(
            game["screenshots"][0]["url"].startswith("https://images.igdb.com/")
        )
        query = provider.requests[-1].content.decode()
        self.assertIn('search "Example";', query)
        self.assertIn("where platforms = (130);", query)
        self.assertIn("limit 2; offset 2;", query)
        self.assertNotIn("example-secret", response.text)
        self.assertNotIn("example-token", response.text)

    async def test_queries_escape_quotes_and_backslashes(self):
        provider = Provider()
        search = 'A\\B"; fields *;'
        async with endpoint_client(provider) as (client, _):
            self.assertEqual(
                (await client.get("/games", params={"search": search})).status_code, 200
            )
        query = provider.requests[-1].content.decode()
        self.assertTrue(
            query.startswith("search " + json.dumps(search) + "; fields id,name,")
        )

    async def test_game_detail_and_missing_cover(self):
        provider = Provider()
        provider.game_responses = [
            httpx.Response(200, json=[{"id": 42, "name": "No cover"}])
        ]
        async with endpoint_client(provider) as (client, _):
            response = await client.get("/games/42")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], 42)
        self.assertIsNone(response.json()["cover"])
        self.assertEqual(response.json()["platforms"], [])
        self.assertEqual(response.json()["screenshots"], [])
        self.assertIn("where id = 42;", provider.requests[-1].content.decode())

    async def test_missing_game_is_404_and_empty_search_is_normal(self):
        provider = Provider()
        provider.game_responses = [
            httpx.Response(200, json=[]),
            httpx.Response(200, json=[]),
        ]
        async with endpoint_client(provider) as (client, _):
            self.assertEqual((await client.get("/games/9")).status_code, 404)
            response = await client.get("/games", params={"search": "unknown"})
        self.assertEqual(response.json()["items"], [])
        self.assertFalse(response.json()["has_more"])

    async def test_platform_list_substring_query_and_optional_logo(self):
        provider = Provider()
        async with endpoint_client(provider) as (client, _):
            response = await client.get("/platforms", params={"search": "Switch"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["items"][0]["name"], "Nintendo Switch")
        self.assertIsNone(response.json()["items"][0]["logo"])
        self.assertIn(
            'where name ~ *"Switch"*;', provider.requests[-1].content.decode()
        )

    async def test_invalid_input_rejected_before_provider_calls(self):
        provider = Provider()
        cases = [
            ("/games", {}),
            ("/games", {"search": " "}),
            ("/games", {"search": "line\nbreak"}),
            ("/games", {"search": "x" * 201}),
            ("/games", {"search": "x", "platform_id": "1; fields *;"}),
            ("/games", {"search": "x", "limit": 51}),
            ("/games", {"search": "x", "offset": -1}),
            ("/games/0", {}),
            ("/games/not-an-id", {}),
            ("/platforms", {"search": " "}),
            ("/platforms", {"limit": 0}),
        ]
        async with endpoint_client(provider) as (client, _):
            for path, params in cases:
                with self.subTest(path=path, params=params):
                    self.assertEqual(
                        (await client.get(path, params=params)).status_code, 422
                    )
        self.assertFalse(provider.requests)

    async def test_upstream_timeout_and_health_failure_codes(self):
        provider = Provider()
        provider.game_responses = [
            httpx.ReadTimeout("private-provider-detail"),
            httpx.ReadTimeout("private-provider-detail"),
        ]
        async with endpoint_client(provider) as (client, _):
            game = await client.get("/games/1")
            health = await client.get("/health")
        self.assertEqual(game.status_code, 504)
        self.assertEqual(health.status_code, 503)
        self.assertNotIn("private-provider-detail", game.text)

    async def test_malformed_game_and_json_and_provider_error_are_safe(self):
        for upstream in [
            httpx.Response(200, json={"not": "a list"}),
            httpx.Response(200, content=b"not-json"),
            httpx.Response(200, json=[{"id": 1}]),
            httpx.Response(
                200, json=[{**GAME, "cover": {"id": 2, "image_id": "../bad"}}]
            ),
            httpx.Response(500, json={"message": "private-provider-detail"}),
        ]:
            with self.subTest(status=upstream.status_code, content=upstream.content):
                provider = Provider()
                provider.game_responses = [upstream]
                async with endpoint_client(provider) as (client, _):
                    response = await client.get("/games/1")
                self.assertEqual(response.status_code, 502)
                self.assertNotIn("private-provider-detail", response.text)

    async def test_openapi_has_discovery_and_library_endpoints(self):
        async with endpoint_client(Provider()) as (client, _):
            response = await client.get("/openapi.json")
        self.assertEqual(
            set(response.json()["paths"]),
            {
                "/health",
                "/games",
                "/games/suggestions",
                "/games/{game_id}",
                "/platforms",
                "/library",
                "/library/{entry_id}",
            },
        )


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.provider = Provider()
        self.clock = Clock()
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self.provider))
        self.client = IGDBClient(
            self.http, SETTINGS, RequestPacer(self.clock, self.clock.sleep), self.clock
        )

    async def asyncTearDown(self):
        await self.http.aclose()

    async def test_expiry_renews_token_and_concurrent_requests_coalesce(self):
        await asyncio.gather(*(self.client.check_health() for _ in range(8)))
        self.assertEqual(self.provider.tokens, 1)
        self.clock.now += 3600
        await self.client.check_health()
        self.assertEqual(self.provider.tokens, 2)

    async def test_401_renews_once_and_persistent_failure_stops(self):
        self.provider.game_responses = [
            httpx.Response(401),
            httpx.Response(200, json=[]),
        ]
        await self.client.check_health()
        self.assertEqual(self.provider.tokens, 2)
        self.provider.game_responses = [httpx.Response(401), httpx.Response(401)]
        with self.assertRaises(IGDBError) as raised:
            await self.client.check_health()
        self.assertEqual(raised.exception.code, "authentication_failed")
        self.assertEqual(self.provider.tokens, 3)

    async def test_rate_limit_short_retry_then_success_and_pacing(self):
        self.provider.game_responses = [
            httpx.Response(429, headers={"Retry-After": "1"}),
            httpx.Response(200, json=[]),
        ]
        await self.client.check_health()
        self.assertGreaterEqual(sum(self.clock.waits), 1)
        self.assertEqual(self.provider.tokens, 1)

    async def test_long_retry_after_returns_without_unbounded_sleep(self):
        self.provider.game_responses = [
            httpx.Response(429, headers={"Retry-After": "60"})
        ]
        with self.assertRaises(IGDBError) as raised:
            await self.client.check_health()
        self.assertEqual(raised.exception.retry_after, 60)
        self.assertEqual(self.clock.waits, [])
        request_count = len(self.provider.requests)
        with self.assertRaises(IGDBError) as repeated:
            await self.client.check_health()
        self.assertEqual(repeated.exception.retry_after, 60)
        self.assertEqual(len(self.provider.requests), request_count)
        self.assertEqual(self.clock.waits, [])

    async def test_persistent_rate_limit_retries_only_once(self):
        self.provider.game_responses = [httpx.Response(429), httpx.Response(429)]
        with self.assertRaises(IGDBError) as raised:
            await self.client.check_health()
        self.assertEqual(raised.exception.code, "rate_limited")
        self.assertEqual(
            len([r for r in self.provider.requests if r.url.host == "api.igdb.com"]), 2
        )

    async def test_rate_limit_http_date_is_supported(self):
        retry = (datetime.now(timezone.utc) + timedelta(seconds=60)).strftime(
            "%a, %d %b %Y %H:%M:%S GMT"
        )
        self.provider.game_responses = [
            httpx.Response(429, headers={"Retry-After": retry})
        ]
        with self.assertRaises(IGDBError) as raised:
            await self.client.check_health()
        self.assertGreater(raised.exception.retry_after, 55)

    async def test_pacer_spaces_concurrent_starts(self):
        times = []
        pacer = RequestPacer(self.clock, self.clock.sleep)

        async def start():
            await pacer.wait()
            times.append(self.clock())

        await asyncio.gather(*(start() for _ in range(10)))
        self.assertTrue(all(b - a >= 0.259 for a, b in zip(times, times[1:])))

    async def test_no_more_than_eight_provider_requests_are_open(self):
        active = maximum = 0
        reached_limit, release = asyncio.Event(), asyncio.Event()

        async def handler(request):
            nonlocal active, maximum
            if request.url.host == "id.twitch.tv":
                return await self.provider(request)
            active += 1
            maximum = max(maximum, active)
            if active == 8:
                reached_limit.set()
            try:
                await release.wait()
                return httpx.Response(200, json=[])
            finally:
                active -= 1

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = IGDBClient(
                http, SETTINGS, RequestPacer(self.clock, self.clock.sleep), self.clock
            )
            tasks = [asyncio.create_task(client.check_health()) for _ in range(12)]
            try:
                await asyncio.wait_for(reached_limit.wait(), timeout=2)
                self.assertEqual(maximum, 8)
            finally:
                release.set()
                await asyncio.gather(*tasks)
        self.assertEqual(maximum, 8)

    async def test_malformed_token_is_safe(self):
        for data in [
            {},
            [],
            {"access_token": "bad\nheader", "expires_in": 3600, "token_type": "bearer"},
            {"access_token": "example", "expires_in": True, "token_type": "bearer"},
        ]:
            self.provider.token_response = httpx.Response(200, json=data)
            with self.assertRaises(IGDBError) as raised:
                await self.client.check_health()
            self.assertEqual(raised.exception.code, "invalid_upstream_response")


class ConfigurationTests(unittest.TestCase):
    def test_env_file_loading_and_environment_precedence_without_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory) / ".env"
            env.write_text(
                'IGDB_CLIENT_ID=file-client\nIGDB_CLIENT_SECRET="file-secret"\n'
            )
            with patch.dict(
                os.environ, {"IGDB_CLIENT_ID": "process-client"}, clear=True
            ):
                settings = load_settings(env)
                self.assertEqual(settings.igdb_client_id, "process-client")
                self.assertEqual(settings.igdb_client_secret, "file-secret")
                self.assertNotIn("IGDB_CLIENT_SECRET", os.environ)
                self.assertNotIn("file-secret", repr(settings))

    def test_backend_env_precedes_root_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root_env, backend_env = (
                Path(directory) / "root.env",
                Path(directory) / "backend.env",
            )
            root_env.write_text(
                "IGDB_CLIENT_ID=root-client\nIGDB_CLIENT_SECRET=root-secret\n"
            )
            backend_env.write_text("IGDB_CLIENT_ID=backend-client\n")
            with (
                patch.dict(os.environ, {}, clear=True),
                patch("app.config.ROOT_ENV_FILE", root_env),
                patch("app.config.ENV_FILE", backend_env),
            ):
                settings = load_settings()
            self.assertEqual(settings.igdb_client_id, "backend-client")
            self.assertEqual(settings.igdb_client_secret, "root-secret")


if __name__ == "__main__":
    unittest.main()
