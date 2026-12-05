import json

import pytest
from fastmcp import Client

from israeli_recipes_mcp import server
from israeli_recipes_mcp.kashrut import classify
from israeli_recipes_mcp.localize import f_to_c, localize
from israeli_recipes_mcp.models import Recipe
from israeli_recipes_mcp.store import Store
from israeli_recipes_mcp.text import normalize, query_terms

RECIPES = [
    Recipe(
        url="https://example.co.il/recipe/pargiyot",
        source="test",
        title="פרגיות בתנור עם סילאן",
        ingredients=['1 ק"ג פרגיות', "3 כפות סילאן", "4 שיני שום"],
        instructions=["מחממים תנור ל-200 מעלות.", "אופים 40 דקות עד שמשחים."],
        total_time_minutes=50,
    ),
    Recipe(
        url="https://example.co.il/recipe/pargiyot-lemon",
        source="test",
        title="פרגיות לימון ושום",
        ingredients=["800 גרם פרגיות", "1 לימון", "שום"],
        instructions=["אופים בתנור שחומם ל-180 מעלות במשך 45 דקות."],
        total_time_minutes=55,
    ),
    Recipe(
        url="https://example.co.il/recipe/cheesecake",
        source="test",
        title="עוגת גבינה אפויה",
        ingredients=["500 גרם גבינה לבנה 5%", '250 מ"ל שמנת מתוקה', "3 ביצים"],
        instructions=["אופים ב-160 מעלות כשעה."],
        total_time_minutes=80,
    ),
]


def test_normalize_strips_niqqud_and_finals():
    assert normalize("שָׁלוֹם") == "שלומ"
    assert "שומ" in query_terms("והשום")


def test_kashrut():
    assert classify(RECIPES[0].ingredients) == "meat"
    assert classify(RECIPES[2].ingredients) == "dairy"
    assert classify(["1 כוס חלב קוקוס", "סוכר"]) == "parve"
    assert classify(["חזה עוף", "שמנת מתוקה"]) == "mixed"


def test_localize():
    assert f_to_c(350) == 180
    out = localize(["1 cup heavy cream", "8 oz cream cheese"], ["Bake at 350°F for 1 hour"])
    assert "240" in out.ingredients[0]
    assert "227 גרם" in out.ingredients[1]
    assert "180°C" in out.instructions[0]
    assert any("שמנת מתוקה" in s for s in out.substitutions)


@pytest.fixture
async def store(tmp_path):
    s = await Store(tmp_path / "t.db").open()
    for r in RECIPES:
        await s.upsert(r)
    server._store = s
    yield s
    await s.close()
    server._store = None


async def test_search_hebrew_prefixes(store):
    hits = await store.search("פרגיות")
    assert {h.url for h in hits} == {RECIPES[0].url, RECIPES[1].url}
    assert (await store.search("גבינה", kashrut="dairy"))[0].title == "עוגת גבינה אפויה"
    assert await store.search("פרגיות", kashrut="dairy") == []


async def test_mcp_tools_end_to_end(store):
    async with Client(server.mcp) as c:
        names = {t.name for t in await c.list_tools()}
        assert {"search_recipes", "ask_recipes_context", "get_recipe", "localize_recipe"} <= names

        res = await c.call_tool("ask_recipes_context", {"question": "כמה זמן אופים פרגיות בתנור?"})
        ctx = res.structured_content or json.loads(res.content[0].text)
        assert ctx["consensus"]["oven_temp_c"] == {"min": 180, "median": 190, "max": 200}
        assert ctx["consensus"]["minutes_mentioned"]["max"] == 45
        assert ctx["snippets"] and all("פרגיות" in s["title"] for s in ctx["snippets"])

        guide = await c.read_resource("guide://israeli-kitchen")
        assert "שמנת מתוקה" in guide[0].text


def test_ingredient_name():
    from israeli_recipes_mcp.context import ingredient_name

    assert ingredient_name("חצי כוס סוכר") == "סוכר"
    assert ingredient_name("3 ביצים L") == "ביצים"
    assert ingredient_name('2 כפות שמן זית (30 מ"ל)') == "שמן זית"
    assert ingredient_name("לבצק:") is None
