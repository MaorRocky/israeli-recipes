"""Walk a source's sitemaps, scrape recipe pages, and index them."""

import asyncio
import logging
import re
import xml.etree.ElementTree as ET

import httpx

from .config import settings
from .scraper import NotARecipe, fetch, make_client, scrape
from .sources import Source
from .store import Store

log = logging.getLogger(__name__)
_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


async def sitemap_urls(client: httpx.AsyncClient, source: Source) -> list[str]:
    """Return recipe page URLs listed in the source's sitemap tree."""
    page_rx, map_rx = re.compile(source.url_filter), re.compile(source.sitemap_filter)
    pending, visited, pages = [source.sitemap], set(), []
    while pending:
        sm = pending.pop(0)
        if sm in visited:
            continue
        visited.add(sm)
        try:
            root = ET.fromstring((await fetch(client, sm)).lstrip().encode())
        except Exception as e:
            log.warning("sitemap %s failed: %s", sm, e)
            continue
        if root.tag == f"{_NS}sitemapindex":
            for loc in root.iter(f"{_NS}loc"):
                if loc.text and map_rx.search(loc.text):
                    pending.append(loc.text.strip())
        else:
            for loc in root.iter(f"{_NS}loc"):
                if loc.text and page_rx.search(loc.text):
                    pages.append(loc.text.strip())
    return pages


async def crawl(store: Store, source: Source, limit: int | None = None, refresh: bool = False) -> dict:
    counts = {"ok": 0, "not_recipe": 0, "error": 0, "skipped": 0}
    async with make_client() as client:
        urls = await sitemap_urls(client, source)
        seen = set() if refresh else await store.seen_urls()
        todo = [u for u in urls if u not in seen]
        counts["skipped"] = len(urls) - len(todo)
        if limit:
            todo = todo[:limit]
        log.info("%s: %d recipe URLs, %d to fetch", source.id, len(urls), len(todo))

        sem = asyncio.Semaphore(settings.crawl_concurrency)

        async def one(url: str) -> None:
            async with sem:
                try:
                    await store.upsert(await scrape(client, url))
                    counts["ok"] += 1
                except NotARecipe:
                    await store.mark_seen(url, "not_recipe")
                    counts["not_recipe"] += 1
                except Exception as e:
                    log.warning("%s: %s", url, e)
                    await store.mark_seen(url, "error")
                    counts["error"] += 1
                await asyncio.sleep(settings.crawl_delay_seconds)
                done = counts["ok"] + counts["not_recipe"] + counts["error"]
                if done % 25 == 0:
                    log.info("%s: %d/%d", source.id, done, len(todo))

        await asyncio.gather(*(one(u) for u in todo))
    return counts
