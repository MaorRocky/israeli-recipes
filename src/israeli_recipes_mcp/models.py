from pydantic import BaseModel, Field


class Recipe(BaseModel):
    url: str
    source: str
    title: str
    description: str = ""
    ingredients: list[str] = Field(default_factory=list)
    instructions: list[str] = Field(default_factory=list)
    total_time_minutes: int | None = None
    yields: str | None = None
    category: str | None = None
    cuisine: str | None = None
    keywords: list[str] = Field(default_factory=list)
    image: str | None = None
    author: str | None = None


class RecipeHit(BaseModel):
    """Compact search result — call get_recipe(url) for the full recipe."""

    url: str
    source: str
    title: str
    description: str = ""
    total_time_minutes: int | None = None
    image: str | None = None
    ingredients_preview: list[str] = Field(default_factory=list)
