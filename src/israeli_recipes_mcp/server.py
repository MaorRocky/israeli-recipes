"""MCP server exposing Israeli recipe search/fetch/localize tools."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.resources import files
from typing import Annotated, Literal

from fastmcp import FastMCP
from pydantic import Field

from .config import settings
from .context import QuestionContext, question_context
from .kashrut import Kashrut
from .localize import LocalizedRecipe, localize
from .models import Recipe, RecipeHit
from .scraper import NotARecipe, make_client, scrape
from .sources import SOURCES
from .store import Store

GUIDE = files("israeli_recipes_mcp").joinpath("guide.md").read_text(encoding="utf-8")

_store: Store | None = None
_lock = asyncio.Lock()


async def store() -> Store:
    global _store
    async with _lock:
        if _store is None:
            _store = await Store(settings.db_path).open()
    return _store


@asynccontextmanager
async def lifespan(_server: FastMCP) -> AsyncIterator[None]:
    # aiosqlite runs a non-daemon thread: close the DB or the process can't exit.
    global _store
    try:
        yield
    finally:
        if _store is not None:
            await _store.close()
            _store = None


mcp = FastMCP(
    name="israeli-recipes",
    lifespan=lifespan,
    instructions=(
        "Knowledge from top Israeli food blogs, searchable in Hebrew or English. "
        "For ANY cooking or food QUESTION from an Israeli user (technique, timing, temperature, "
        "substitutions, what goes with what), call ask_recipes_context first and ground your answer "
        "in the returned excerpts. To find dishes, use search_recipes (Hebrew queries work best) and "
        "get_recipe for full details. Answer with Israeli ingredients, metric units and °C. "
        "Read resource guide://israeli-kitchen for background."
    ),
)


Occasion = Literal[
    "shabbat",
    "rosh_hashana",
    "hanukkah",
    "tu_bishvat",
    "purim",
    "pesach",
    "shavuot",
    "sukkot",
    "yom_kippur_break_fast",
    "summer",
    "winter",
]
_OCCASION_QUERIES: dict[str, tuple[str, Kashrut | None]] = {
    "shabbat": ("שבת חלה חמין קוגל עוף בתנור", None),
    "rosh_hashana": ("ראש השנה דבש תפוחים רימונים עוגת דבש סלק", None),
    "hanukkah": ("סופגניות לביבות חנוכה", None),
    "tu_bishvat": ('פירות יבשים תמרים ט"ו בשבט', None),
    "purim": ("אוזני המן פורים", None),
    "pesach": ("פסח מצה כשר לפסח קמח מצה", None),
    "shavuot": ("שבועות עוגת גבינה פשטידה בלינצ'ס", "dairy"),
    "sukkot": ("סוכות ממולאים תבשיל", None),
    "yom_kippur_break_fast": ("שבירת צום עוגה קלה", None),
    "summer": ("קיץ סלט אבטיח קר מרענן", None),
    "winter": ("חורף מרק תבשיל חם", None),
}


@mcp.tool
async def search_recipes(
    query: Annotated[
        str,
        Field(description="Dish, ingredient or idea. Hebrew works best, e.g. 'שקשוקה', 'עוגת גבינה אפויה'."),
    ],
    limit: Annotated[int, Field(ge=1, le=50)] = 10,
    source: Annotated[str | None, Field(description=f"Restrict to one blog: {', '.join(SOURCES)}")] = None,
    max_minutes: Annotated[int | None, Field(description="Max total time in minutes")] = None,
    kashrut: Annotated[Kashrut | None, Field(description="meat / dairy / parve (heuristic)")] = None,
    exclude_ingredients: Annotated[
        list[str] | None, Field(description="Ingredients to avoid, e.g. ['אגוזים']")
    ] = None,
) -> list[RecipeHit]:
    """Search indexed recipes from Israeli food blogs. Returns compact hits; use get_recipe(url) for full details."""
    s = await store()
    return await s.search(
        query,
        limit=limit,
        source=source,
        max_minutes=max_minutes,
        kashrut=kashrut,
        exclude_ingredients=exclude_ingredients,
    )


@mcp.tool
async def ask_recipes_context(
    question: Annotated[
        str,
        Field(
            description="The user's cooking question, ideally in Hebrew, e.g. 'כמה זמן אופים פרגיות בתנור?'"
        ),
    ],
    max_recipes: Annotated[int, Field(ge=1, le=20)] = 8,
) -> QuestionContext:
    """Grounding context for answering a cooking QUESTION the Israeli way.

    Finds recipes from Israeli blogs relevant to the question, returns the specific lines that
    address it (with source URLs), and a consensus across recipes: oven temperature range,
    cooking-time range, and the most common ingredients. Use this before answering
    technique/timing/substitution/pairing questions."""
    return await question_context(await store(), question, max_recipes=max_recipes)


@mcp.tool
async def get_recipe(url: str) -> Recipe:
    """Full recipe (ingredients, steps, time, yield) for a URL. Fetches and indexes it live if not yet indexed."""
    s = await store()
    if (r := await s.get(url)) is not None:
        return r
    if not settings.live_fetch:
        raise ValueError("Recipe not indexed and live fetch is disabled")
    async with make_client() as client:
        try:
            r = await scrape(client, url)
        except NotARecipe as e:
            raise ValueError(f"No structured recipe found at {url}: {e}") from e
    await s.upsert(r)
    return r


@mcp.tool
async def localize_recipe(
    url: Annotated[str | None, Field(description="Recipe URL (any site) to localize")] = None,
    ingredients: Annotated[list[str] | None, Field(description="Or pass ingredient lines directly")] = None,
    instructions: list[str] | None = None,
) -> LocalizedRecipe:
    """Adapt a foreign recipe to an Israeli kitchen: cups/oz/lb → ml/grams, °F → °C, and
    ingredient substitutions to what Israeli supermarkets sell (e.g. heavy cream → שמנת מתוקה 32%)."""
    if url:
        r = await get_recipe(url)
        ingredients, instructions = r.ingredients, r.instructions
    if not ingredients:
        raise ValueError("Provide url or ingredients")
    return localize(ingredients, instructions or [])


@mcp.tool
async def suggest_for_occasion(
    occasion: Occasion,
    limit: Annotated[int, Field(ge=1, le=30)] = 10,
    kashrut: Kashrut | None = None,
) -> list[RecipeHit]:
    """Recipe ideas for an Israeli holiday, Shabbat or season."""
    query, default_kashrut = _OCCASION_QUERIES[occasion]
    s = await store()
    return await s.search(query, limit=limit, kashrut=kashrut or default_kashrut)


@mcp.tool
async def list_sources() -> list[dict]:
    """Indexed Israeli food blogs and how many recipes each has."""
    counts = await (await store()).stats()
    return [
        {"id": s.id, "name": s.name, "homepage": s.homepage, "recipes": counts.get(s.id, 0)}
        for s in SOURCES.values()
    ]


@mcp.resource("guide://israeli-kitchen", mime_type="text/markdown")
def israeli_kitchen_guide() -> str:
    """Israeli cooking context: units, local ingredients, kashrut, holidays, taste profile."""
    return GUIDE


@mcp.prompt
def israeli_cook(request: str) -> str:
    """Answer a cooking request the way an Israeli home cook would want it."""
    return (
        f"{GUIDE}\n\n---\nUser request: {request}\n\n"
        "Use search_recipes (in Hebrew) to ground your answer in recipes from Israeli blogs, "
        "cite the source URLs, and adapt quantities to metric and local products."
    )
