"""Load backend credentials without changing the process environment."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
ROOT_ENV_FILE = ENV_FILE.parent.parent / ".env"
DEFAULT_DATABASE_PATH = ENV_FILE.parent / "data" / "encyclomedia.db"


@dataclass(frozen=True)
class Settings:
    igdb_client_id: str = field(default="", repr=False)
    igdb_client_secret: str = field(default="", repr=False)
    database_path: Path = DEFAULT_DATABASE_PATH

    @property
    def configured(self) -> bool:
        return bool(self.igdb_client_id and self.igdb_client_secret)


def load_settings(env_file: Path | None = None) -> Settings:
    if env_file is None:
        values = dotenv_values(ROOT_ENV_FILE, interpolate=False)
        values.update(dotenv_values(ENV_FILE, interpolate=False))
    else:
        values = dotenv_values(env_file, interpolate=False)

    def value(name: str) -> str:
        return (os.environ.get(name, values.get(name)) or "").strip()

    database = (
        Path(value("DATABASE_PATH"))
        if value("DATABASE_PATH")
        else DEFAULT_DATABASE_PATH
    )
    if not database.is_absolute():
        database = ENV_FILE.parent / database
    return Settings(
        value("IGDB_CLIENT_ID"), value("IGDB_CLIENT_SECRET"), database.resolve()
    )
