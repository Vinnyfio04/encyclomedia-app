"""Live endpoint smoke check. Uses local credentials and prints public metadata only.

Run from the repository root:
  .tools/uv/uv.exe --directory backend run --locked python -m scripts.verify_igdb
"""

import asyncio
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import httpx

from app.config import Settings, load_settings
from app.main import create_app


class VerificationFailure(Exception):
    pass


async def _verify(database_path: Path) -> dict:
    settings = load_settings()
    if not settings.configured:
        raise VerificationFailure("Backend IGDB credentials are not configured.")
    app = create_app(settings, database_path=database_path)
    report = {"health": None, "platforms": [], "searches": [], "detail": None}
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://verification"
        ) as client:

            async def get(path: str, **params) -> dict:
                response = await client.get(path, params=params)
                # A failure here must never print the response or actual credentials.
                for secret in (settings.igdb_client_id, settings.igdb_client_secret):
                    if secret in response.text:
                        raise VerificationFailure(
                            "A response exposed credential material."
                        )
                if response.status_code != 200:
                    code = (
                        response.json()
                        .get("detail", {})
                        .get("code", "unexpected_status")
                    )
                    raise VerificationFailure(
                        f"{path}: HTTP {response.status_code} ({code})."
                    )
                return response.json()

            report["health"] = await get("/health")
            platforms = (await get("/platforms", search="Switch", limit=50))["items"]
            covers = []
            for name, search in (
                ("Nintendo Switch", "Zelda"),
                ("Nintendo Switch 2", "Mario"),
            ):
                platform = next(
                    (item for item in platforms if item["name"] == name), None
                )
                if platform is None:
                    raise VerificationFailure(
                        f"The platform lookup did not include {name}."
                    )
                report["platforms"].append({"id": platform["id"], "name": name})
                games = await get(
                    "/games", search=search, platform_id=platform["id"], limit=2
                )
                if not games["items"]:
                    raise VerificationFailure(
                        f"No games returned for the {name} smoke search."
                    )
                for game in games["items"]:
                    if platform["id"] not in [item["id"] for item in game["platforms"]]:
                        raise VerificationFailure(
                            "A returned game did not match its platform filter."
                        )
                    if game["cover"]:
                        covers.append(game["cover"]["url"])
                first = games["items"][0]
                report["searches"].append(
                    {
                        "search": search,
                        "platform_id": platform["id"],
                        "returned": len(games["items"]),
                        "sample_id": first["id"],
                        "sample_name": first["name"],
                        "has_cover": first["cover"] is not None,
                        "artworks": len(first["artworks"]),
                        "screenshots": len(first["screenshots"]),
                    }
                )
            game_id = report["searches"][0]["sample_id"]
            detail = await get(f"/games/{game_id}")
            if detail["id"] != game_id:
                raise VerificationFailure("Game detail ID did not match its request.")
            report["detail"] = {
                "id": detail["id"],
                "name": detail["name"],
                "platform_count": len(detail["platforms"]),
            }
            suggestion_query = {"search": "Mario", "platform_id": 508, "limit": 2}
            first_suggestions = await client.get(
                "/games/suggestions", params=suggestion_query
            )
            repeated = await client.get("/games/suggestions", params=suggestion_query)
            if (
                first_suggestions.status_code != 200
                or first_suggestions.headers.get("x-cache") != "MISS"
                or repeated.headers.get("x-cache") != "HIT"
            ):
                raise VerificationFailure(
                    "Suggestion cache miss/hit verification failed."
                )
            if any(
                "screenshots" in item or "artworks" in item
                for item in first_suggestions.json()["items"]
            ):
                raise VerificationFailure(
                    "Suggestions included full-detail image collections."
                )
            report["cache"] = {
                "suggestions_initial": "MISS",
                "suggestions_repeat": "HIT",
            }
            saved = await client.post(
                "/library",
                json={
                    "igdb_id": game_id,
                    "played_platform_id": 130,
                    "playtime_minutes": 120,
                },
            )
            if saved.status_code != 201:
                raise VerificationFailure(
                    "Saving the verification library selection failed."
                )
            for index in range(4):
                manual = await client.post(
                    "/library",
                    json={
                        "name": f"Verification manual {index}",
                        "platform_name": "Verification console",
                        "playtime_minutes": index,
                    },
                )
                if manual.status_code != 201:
                    raise VerificationFailure(
                        "Saving a temporary manual library entry failed."
                    )
            first_page = await get("/library", limit=2)
            second_page = await get("/library", limit=2, offset=2)
            if (
                first_page["total"] != 5
                or len(first_page["items"]) != 2
                or set(e["id"] for e in first_page["items"])
                & set(e["id"] for e in second_page["items"])
            ):
                raise VerificationFailure("Library pagination verification failed.")
            report["library"] = {
                "total": 5,
                "first_page_items": 2,
                "second_page_items": 2,
            }
            if not covers:
                raise VerificationFailure("Live results contained no cover to verify.")
            async with httpx.AsyncClient(timeout=10) as images:
                image = await images.head(covers[0])
                if image.status_code != 200 or not image.headers.get(
                    "content-type", ""
                ).startswith("image/"):
                    raise VerificationFailure(
                        "The sample cover URL did not resolve to an image."
                    )
                report["cover_url_check"] = {
                    "status": image.status_code,
                    "content_type": image.headers["content-type"],
                }

    async def no_network(request):
        raise VerificationFailure(
            "An offline cache/library read attempted provider access."
        )

    offline = create_app(Settings(), httpx.MockTransport(no_network), database_path)
    async with offline.router.lifespan_context(offline):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(offline), base_url="http://verification"
        ) as client:
            cached = await client.get("/games/suggestions", params=suggestion_query)
            library = await client.get("/library", params={"limit": 2})
            if (
                cached.status_code != 200
                or cached.headers.get("x-cache") != "HIT"
                or library.json()["total"] != 5
            ):
                raise VerificationFailure(
                    "Persistent offline reads failed after app restart."
                )
    report["cache"]["after_restart_without_credentials"] = "HIT"
    report["library"]["offline_after_restart"] = True
    with closing(sqlite3.connect(database_path)) as db:
        integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
        violations = db.execute("PRAGMA foreign_key_check").fetchall()
        journal = db.execute("PRAGMA journal_mode").fetchone()[0]
        if integrity != "ok" or violations or journal != "delete":
            raise VerificationFailure(
                "SQLite integrity, relationship, or journal check failed."
            )
        report["sqlite"] = {
            "integrity": integrity,
            "foreign_key_violations": 0,
            "journal_mode": journal,
        }
    report["isolated_temporary_database"] = True
    return report


async def verify() -> dict:
    scratch = Path(__file__).resolve().parents[2] / ".scratch"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        return await _verify(Path(directory) / "verification.db")


if __name__ == "__main__":
    try:
        result = asyncio.run(verify())
    except VerificationFailure as error:
        print(json.dumps({"result": "failed", "message": str(error)}))
        raise SystemExit(1) from None
    except Exception as error:
        # HTTP exceptions can contain request details; do not print their text.
        print(json.dumps({"result": "failed", "error_type": type(error).__name__}))
        raise SystemExit(1) from None
    print(json.dumps({"result": "passed", **result}, indent=2))
