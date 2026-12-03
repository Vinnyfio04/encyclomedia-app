"""Public metadata contracts. No provider credentials are part of these models."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

SearchText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
        pattern=r"^[^\x00-\x1f\x7f]+$",
    ),
]


class Image(BaseModel):
    id: int = Field(gt=0)
    image_id: str
    url: str
    thumbnail_url: str
    width: int | None = None
    height: int | None = None


class Platform(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1)
    slug: str | None = None
    abbreviation: str | None = None
    logo: Image | None = None


class Game(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1)
    slug: str | None = None
    platforms: list[Platform] = Field(default_factory=list)
    cover: Image | None = None
    artworks: list[Image] = Field(default_factory=list)
    screenshots: list[Image] = Field(default_factory=list)


class Page(BaseModel):
    limit: int
    offset: int
    has_more: bool


class GamesPage(Page):
    items: list[Game]


class PlatformsPage(Page):
    items: list[Platform]


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    provider: Literal["igdb"] = "igdb"
    authenticated: Literal[True] = True


class PlatformLabel(BaseModel):
    id: int = Field(gt=0)
    name: str


class CoverSummary(BaseModel):
    id: int = Field(gt=0)
    image_id: str
    url: str


class GameCard(BaseModel):
    id: int | None = Field(default=None, gt=0)
    name: str
    slug: str | None = None
    platforms: list[PlatformLabel] = Field(default_factory=list)
    cover: CoverSummary | None = None


class GameSuggestion(GameCard):
    id: int = Field(gt=0)


class SuggestionsPage(Page):
    items: list[GameSuggestion]


def summarize_game(game: Game) -> GameSuggestion:
    cover = None
    if game.cover:
        cover = CoverSummary(
            id=game.cover.id,
            image_id=game.cover.image_id,
            url=f"https://images.igdb.com/igdb/image/upload/t_cover_small/{game.cover.image_id}.jpg",
        )
    return GameSuggestion(
        id=game.id,
        name=game.name,
        slug=game.slug,
        cover=cover,
        platforms=[PlatformLabel(id=p.id, name=p.name) for p in game.platforms],
    )


class LibraryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    igdb_id: int | None = Field(default=None, gt=0, le=2**31 - 1)
    name: SearchText | None = None
    played_platform_id: int | None = Field(default=None, gt=0, le=2**31 - 1)
    platform_name: SearchText | None = None
    playtime_minutes: int = Field(default=0, ge=0, le=2**31 - 1, strict=True)

    @model_validator(mode="after")
    def validate_source(self):
        if (self.igdb_id is None) == (self.name is None):
            raise ValueError("Provide either igdb_id or a manual name, exclusively.")
        if self.platform_name and (self.igdb_id is not None or self.played_platform_id):
            raise ValueError(
                "platform_name is for manual entries without a platform ID."
            )
        return self


class PlayedPlatform(BaseModel):
    id: int | None = None
    name: str


class LibraryEntry(BaseModel):
    id: int
    game: GameCard
    played_platform: PlayedPlatform | None = None
    playtime_minutes: int
    added_at: datetime


class LibraryPage(Page):
    total: int
    items: list[LibraryEntry]
