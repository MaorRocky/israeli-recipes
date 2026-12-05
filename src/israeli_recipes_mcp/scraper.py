"""Fetch a page and extract a structured Recipe (schema.org JSON-LD / microdata)."""

from collections.abc import Callable
from typing import Any, TypeVar

import httpx
from recipe_scrapers import scrape_html
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .config import settings
from .models import Recipe
from .sources import source_for_url

T = TypeVar("T")


class NotARecipe(Exception):
    pass


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": settings.user_agent, "Accept-Language": "he-IL,he;q=0.9,en;q=0.8"},
        timeout=settings.http_timeout,
        follow_redirects=True,
        http2=False,
    )


@retry(
    retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=10),
    reraise=True,
)
async def fetch(client: httpx.AsyncClient, url: str) -> str:
    resp = await client.get(url)
    if resp.status_code in (429,) or resp.status_code >= 500:
        resp.raise_for_status()
    if resp.status_code >= 400:
        raise NotARecipe(f"HTTP {resp.status_code}")
    return resp.text


def _safe[T](fn: Callable[[], T], default: Any = None) -> T | Any:
    try:
        value = fn()
    except Exception:
        return default
    return value if value not in ("", None, []) else default


def parse(html: str, url: str) -> Recipe:
    try:
        s = scrape_html(html, url, supported_only=False)
    except Exception as e:  # no schema.org Recipe on the page
        raise NotARecipe(str(e)) from e

    title = _safe(s.title)
    ingredients = _safe(s.ingredients, [])
    if not title or not ingredients:
        raise NotARecipe("missing title or ingredients")

    instructions = _safe(s.instructions_list, None) or [
        line for line in (_safe(s.instructions, "") or "").splitlines() if line.strip()
    ]
    keywords = _safe(s.keywords, []) or []
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(",") if k.strip()]

    src = source_for_url(url)
    return Recipe(
        url=url,
        source=src.id if src else httpx.URL(url).host,
        title=title,
        description=_safe(s.description, "") or "",
        ingredients=ingredients,
        instructions=instructions,
        total_time_minutes=_safe(s.total_time),
        yields=_safe(s.yields),
        category=_safe(s.category),
        cuisine=_safe(s.cuisine),
        keywords=keywords,
        image=_safe(s.image),
        author=_safe(s.author),
    )


async def scrape(client: httpx.AsyncClient, url: str) -> Recipe:
    return parse(await fetch(client, url), url)
