"""CLI entry point: `israeli-recipes-mcp serve|crawl|search`."""

import argparse
import asyncio
import json
import logging


def main() -> None:
    p = argparse.ArgumentParser(prog="israeli-recipes-mcp")
    sub = p.add_subparsers(dest="cmd", required=True)

    sv = sub.add_parser("serve", help="Run the MCP server")
    sv.add_argument("--http", action="store_true", help="Streamable HTTP instead of stdio")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)

    cr = sub.add_parser("crawl", help="Index recipes from blog sitemaps")
    cr.add_argument("sources", nargs="*", help="Source ids (default: all)")
    cr.add_argument("--limit", type=int, help="Max pages per source")
    cr.add_argument("--refresh", action="store_true", help="Re-fetch already seen URLs")

    se = sub.add_parser("search", help="Query the local index")
    se.add_argument("query")
    se.add_argument("--limit", type=int, default=5)

    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.cmd == "serve":
        from .server import mcp

        if args.http:
            mcp.run(transport="http", host=args.host, port=args.port)
        else:
            mcp.run()
    elif args.cmd == "crawl":
        asyncio.run(_crawl(args.sources, args.limit, args.refresh))
    elif args.cmd == "search":
        asyncio.run(_search(args.query, args.limit))


async def _crawl(source_ids: list[str], limit: int | None, refresh: bool) -> None:
    from .config import settings
    from .crawler import crawl
    from .sources import SOURCES
    from .store import Store

    store = await Store(settings.db_path).open()
    try:
        for sid in source_ids or list(SOURCES):
            counts = await crawl(store, SOURCES[sid], limit=limit, refresh=refresh)
            print(sid, counts)
    finally:
        await store.close()


async def _search(query: str, limit: int) -> None:
    from .config import settings
    from .store import Store

    store = await Store(settings.db_path).open()
    try:
        for hit in await store.search(query, limit=limit):
            print(json.dumps(hit.model_dump(), ensure_ascii=False))
    finally:
        await store.close()
