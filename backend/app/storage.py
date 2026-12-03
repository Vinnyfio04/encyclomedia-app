"""Project-local SQLite storage. Provider metadata never owns personal library data."""

import json
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from app.models import (
    Game,
    GameCard,
    GamesPage,
    GameSuggestion,
    LibraryCreate,
    LibraryEntry,
    LibraryPage,
    Platform,
    PlatformsPage,
    PlayedPlatform,
    SuggestionsPage,
    summarize_game,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
METADATA_TTL = 7 * 24 * 60 * 60
SEARCH_TTL = 10 * 60
NEGATIVE_TTL = 60
STALE_SEARCH_TTL = 24 * 60 * 60


class StorageError(Exception):
    """Safe storage error: never expose database paths or SQL values to callers."""


class LibraryError(Exception):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class CacheEntry:
    value: Game | GamesPage | SuggestionsPage | PlatformsPage
    cached_at: float
    expires_at: float


SCHEMA = (
    """CREATE TABLE game_metadata (
        igdb_id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL,
        summary_payload TEXT NOT NULL, detail_payload TEXT,
        summary_cached_at REAL NOT NULL, detail_cached_at REAL)""",
    """CREATE TABLE platforms (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL)""",
    """CREATE TABLE game_platforms (
        game_id INTEGER NOT NULL REFERENCES game_metadata(igdb_id),
        platform_id INTEGER NOT NULL REFERENCES platforms(id),
        PRIMARY KEY(game_id, platform_id))""",
    """CREATE TABLE search_cache (
        cache_key TEXT PRIMARY KEY, kind TEXT NOT NULL,
        ids TEXT NOT NULL, has_more INTEGER NOT NULL,
        cached_at REAL NOT NULL, expires_at REAL NOT NULL)""",
    "CREATE INDEX search_cache_expiry ON search_cache(expires_at)",
    """CREATE TABLE library_entries (
        id INTEGER PRIMARY KEY, igdb_id INTEGER REFERENCES game_metadata(igdb_id),
        manual_name TEXT, manual_name_key TEXT,
        played_platform_id INTEGER REFERENCES platforms(id), platform_name TEXT,
        playtime_minutes INTEGER NOT NULL DEFAULT 0 CHECK(playtime_minutes >= 0),
        added_at REAL NOT NULL,
        CHECK((igdb_id IS NOT NULL AND manual_name IS NULL) OR
              (igdb_id IS NULL AND manual_name IS NOT NULL AND length(trim(manual_name)) > 0)))""",
    """CREATE UNIQUE INDEX library_igdb_platform ON library_entries(
        igdb_id, coalesce(played_platform_id, 0)) WHERE igdb_id IS NOT NULL""",
    "CREATE INDEX library_platform_page ON library_entries(played_platform_id, id DESC)",
    "CREATE INDEX library_game ON library_entries(igdb_id)",
)


class Storage:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time):
        self.path = Path(path).resolve()
        self.clock = clock
        if not self.path.is_relative_to(PROJECT_ROOT):
            raise StorageError("The database must be inside the project directory.")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise StorageError("The local database directory is unavailable.") from None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' LIMIT 1"
                ).fetchone():
                    raise StorageError("The database has an unrecognized schema.")
                for statement in SCHEMA:
                    db.execute(statement)
                db.execute("PRAGMA user_version=1")
            elif version != 1:
                raise StorageError("The database schema version is not supported.")

    @contextmanager
    def connection(self):
        try:
            with closing(sqlite3.connect(self.path, timeout=5)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                with db:
                    yield db
        except (sqlite3.Error, OSError, OverflowError):
            raise StorageError("The local database is unavailable.") from None
        except (ValueError, ValidationError, KeyError, TypeError):
            raise StorageError(
                "The local database contains invalid metadata."
            ) from None

    def _put_platform(self, db, platform: Platform):
        previous = db.execute(
            "SELECT payload FROM platforms WHERE id=?", (platform.id,)
        ).fetchone()
        if previous:
            # A lean suggestion does not erase a previously fetched platform logo.
            old = Platform.model_validate_json(previous[0])
            platform = Platform.model_validate(
                {**old.model_dump(), **platform.model_dump(exclude_none=True)}
            )
        db.execute(
            "INSERT INTO platforms VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,payload=excluded.payload",
            (platform.id, platform.name, platform.model_dump_json()),
        )

    def _put_game(self, db, game: Game | GameSuggestion, full: bool, now: float):
        summary = summarize_game(game) if isinstance(game, Game) else game
        db.execute(
            """INSERT INTO game_metadata VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(igdb_id) DO UPDATE SET
            name=excluded.name, name_key=excluded.name_key,
            summary_payload=excluded.summary_payload, summary_cached_at=excluded.summary_cached_at,
            detail_payload=CASE WHEN ? THEN excluded.detail_payload ELSE game_metadata.detail_payload END,
            detail_cached_at=CASE WHEN ? THEN excluded.detail_cached_at ELSE game_metadata.detail_cached_at END""",
            (
                game.id,
                game.name,
                game.name.casefold(),
                summary.model_dump_json(),
                game.model_dump_json() if full else None,
                now,
                now if full else None,
                full,
                full,
            ),
        )
        db.execute("DELETE FROM game_platforms WHERE game_id=?", (game.id,))
        for platform in game.platforms:
            actual = (
                platform
                if isinstance(platform, Platform)
                else Platform(**platform.model_dump())
            )
            self._put_platform(db, actual)
            db.execute(
                "INSERT OR IGNORE INTO game_platforms VALUES (?,?)",
                (game.id, platform.id),
            )

    def put_game(self, game: Game):
        with self.connection() as db:
            self._put_game(db, game, True, self.clock())

    def get_detail(self, game_id: int) -> CacheEntry | None:
        with self.connection() as db:
            row = db.execute(
                "SELECT detail_payload,detail_cached_at FROM game_metadata WHERE igdb_id=?",
                (game_id,),
            ).fetchone()
            if row is None or row[0] is None:
                return None
            return CacheEntry(
                Game.model_validate_json(row[0]), row[1], row[1] + METADATA_TTL
            )

    def has_game(self, game_id: int) -> bool:
        with self.connection() as db:
            return (
                db.execute(
                    "SELECT 1 FROM game_metadata WHERE igdb_id=?", (game_id,)
                ).fetchone()
                is not None
            )

    def put_page(
        self, key: str, kind: str, page: GamesPage | SuggestionsPage | PlatformsPage
    ):
        now = self.clock()
        with self.connection() as db:
            for item in page.items:
                if kind == "platforms":
                    self._put_platform(db, item)
                else:
                    self._put_game(db, item, kind == "games", now)
            db.execute(
                "DELETE FROM search_cache WHERE expires_at < ?",
                (now - STALE_SEARCH_TTL,),
            )
            db.execute(
                "INSERT OR REPLACE INTO search_cache VALUES (?,?,?,?,?,?)",
                (
                    key,
                    kind,
                    json.dumps([item.id for item in page.items]),
                    page.has_more,
                    now,
                    now + (SEARCH_TTL if page.items else NEGATIVE_TTL),
                ),
            )

    def get_page(
        self, key: str, kind: str, limit: int, offset: int
    ) -> CacheEntry | None:
        with self.connection() as db:
            db.execute("BEGIN")
            row = db.execute(
                "SELECT * FROM search_cache WHERE cache_key=? AND kind=?", (key, kind)
            ).fetchone()
            if row is None or self.clock() - row["expires_at"] > STALE_SEARCH_TTL:
                return None
            ids = json.loads(row["ids"])
            items = []
            for item_id in ids:
                if kind == "platforms":
                    stored = db.execute(
                        "SELECT payload FROM platforms WHERE id=?", (item_id,)
                    ).fetchone()
                    model = Platform
                else:
                    column = "detail_payload" if kind == "games" else "summary_payload"
                    stored = db.execute(
                        f"SELECT {column} FROM game_metadata WHERE igdb_id=?",
                        (item_id,),
                    ).fetchone()
                    model = Game if kind == "games" else GameSuggestion
                if stored is None or stored[0] is None:
                    return None
                items.append(model.model_validate_json(stored[0]))
            page_model = {
                "games": GamesPage,
                "suggestions": SuggestionsPage,
                "platforms": PlatformsPage,
            }[kind]
            page = page_model(
                items=items, limit=limit, offset=offset, has_more=bool(row["has_more"])
            )
            return CacheEntry(page, row["cached_at"], row["expires_at"])

    def _library_entry(self, row) -> LibraryEntry:
        game = (
            GameCard.model_validate_json(row["summary_payload"])
            if row["igdb_id"]
            else GameCard(name=row["manual_name"])
        )
        played = (
            PlayedPlatform(id=row["played_platform_id"], name=row["platform_name"])
            if row["platform_name"]
            else None
        )
        return LibraryEntry(
            id=row["id"],
            game=game,
            played_platform=played,
            playtime_minutes=row["playtime_minutes"],
            added_at=datetime.fromtimestamp(row["added_at"], timezone.utc),
        )

    def _entry_row(self, db, entry_id: int):
        return db.execute(
            """SELECT l.*,g.summary_payload FROM library_entries l
            LEFT JOIN game_metadata g ON g.igdb_id=l.igdb_id WHERE l.id=?""",
            (entry_id,),
        ).fetchone()

    def add_library(self, entry: LibraryCreate) -> LibraryEntry:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            platform_name = entry.platform_name
            if entry.igdb_id is not None:
                metadata = db.execute(
                    "SELECT summary_payload FROM game_metadata WHERE igdb_id=?",
                    (entry.igdb_id,),
                ).fetchone()
                if metadata is None:
                    raise LibraryError("Game metadata was not found.", 404)
                game = GameSuggestion.model_validate_json(metadata[0])
                if entry.played_platform_id:
                    selected = next(
                        (p for p in game.platforms if p.id == entry.played_platform_id),
                        None,
                    )
                    if selected is None:
                        raise LibraryError(
                            "The selected platform is not supported by this game."
                        )
                    platform_name = selected.name
            elif entry.played_platform_id:
                platform = db.execute(
                    "SELECT name FROM platforms WHERE id=?", (entry.played_platform_id,)
                ).fetchone()
                if platform is None:
                    raise LibraryError(
                        "Unknown platform. Look it up first or use a manual platform_name."
                    )
                platform_name = platform[0]
            try:
                result = db.execute(
                    """INSERT INTO library_entries(
                    igdb_id,manual_name,manual_name_key,played_platform_id,platform_name,playtime_minutes,added_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (
                        entry.igdb_id,
                        entry.name,
                        entry.name.casefold() if entry.name else None,
                        entry.played_platform_id,
                        platform_name,
                        entry.playtime_minutes,
                        self.clock(),
                    ),
                )
            except sqlite3.IntegrityError:
                raise LibraryError(
                    "This game and played platform are already in the library.", 409
                ) from None
            return self._library_entry(self._entry_row(db, result.lastrowid))

    def get_library_entry(self, entry_id: int) -> LibraryEntry | None:
        with self.connection() as db:
            row = self._entry_row(db, entry_id)
            return self._library_entry(row) if row else None

    def list_library(
        self, search: str | None, platform_id: int | None, limit: int, offset: int
    ) -> LibraryPage:
        clauses, parameters = [], []
        if search:
            term = (
                search.casefold()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            clauses.append("coalesce(l.manual_name_key,g.name_key) LIKE ? ESCAPE '\\'")
            parameters.append(f"%{term}%")
        if platform_id is not None:
            clauses.append("l.played_platform_id=?")
            parameters.append(platform_id)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        source = (
            " FROM library_entries l LEFT JOIN game_metadata g ON g.igdb_id=l.igdb_id"
        )
        with self.connection() as db:
            db.execute("BEGIN")
            total = db.execute(
                "SELECT count(*)" + source + where, parameters
            ).fetchone()[0]
            rows = db.execute(
                "SELECT l.*,g.summary_payload"
                + source
                + where
                + " ORDER BY l.id DESC LIMIT ? OFFSET ?",
                [*parameters, limit, offset],
            ).fetchall()
            return LibraryPage(
                items=[self._library_entry(row) for row in rows],
                total=total,
                limit=limit,
                offset=offset,
                has_more=offset + len(rows) < total,
            )
