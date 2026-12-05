# israeli-recipes-mcp

An MCP server that gives AI agents (Claude, ChatGPT, Gemini, Cursor…) Israeli cooking knowledge:
recipes from top Israeli food blogs, searchable in Hebrew, plus grounded answers to cooking
questions that match Israeli ingredients, units and taste.

## Tools

| Tool | What it does |
|---|---|
| `ask_recipes_context(question)` | **For questions** ("כמה זמן אופים פרגיות?", "במה מחליפים שמנת מתוקה?"). Finds relevant recipes, returns the exact lines that address the question with source URLs, and a consensus across recipes: oven °C range, time range, common ingredients. |
| `search_recipes(query, kashrut, max_minutes, exclude_ingredients, source)` | Hebrew-aware full-text recipe search (handles niqqud, final letters, prefixes like ו/ה/ב). |
| `get_recipe(url)` | Full structured recipe. Fetches and indexes it live if it's not indexed yet. |
| `localize_recipe(url \| ingredients)` | Converts a foreign recipe for an Israeli kitchen: cups/oz/lb → ml/g, °F → °C, inches → cm, and substitutes local products (heavy cream → שמנת מתוקה 32%). |
| `suggest_for_occasion(occasion)` | Shabbat, holidays, seasons. |
| `list_sources()` | Indexed blogs and recipe counts. |

Plus resource `guide://israeli-kitchen` and prompt `israeli_cook`.

## Setup

```bash
uv sync
uv run israeli-recipes-mcp crawl              # index all sources (resumable; add --limit N to sample)
uv run israeli-recipes-mcp search "שקשוקה"    # sanity check
```

## Connect

**Claude Code**

```bash
claude mcp add israeli-recipes -- uv --directory /Users/maor/Develop/israeli-recipes-mcp run israeli-recipes-mcp serve
```

**Claude Desktop / Cursor** (`mcpServers` JSON):

```json
{
  "israeli-recipes": {
    "command": "uv",
    "args": ["--directory", "/Users/maor/Develop/israeli-recipes-mcp", "run", "israeli-recipes-mcp", "serve"]
  }
}
```

**ChatGPT / Gemini / remote clients**: run over HTTP and expose it publicly:

```bash
uv run israeli-recipes-mcp serve --http --host 0.0.0.0 --port 8000   # endpoint: /mcp
```

## Adding a blog

Add a `Source` in `src/israeli_recipes_mcp/sources.py` with its sitemap URL and a regex for
recipe URLs. Any site with schema.org `Recipe` markup works (most WordPress recipe plugins emit it).

## Layout

```
src/israeli_recipes_mcp/
  server.py    MCP tools / resource / prompt (FastMCP)
  context.py   question → relevant excerpts + cross-recipe consensus
  store.py     SQLite FTS5 (trigram) index
  crawler.py   async sitemap walker
  scraper.py   httpx fetch + recipe-scrapers (schema.org) parsing
  localize.py  US/EU → Israeli units & ingredients
  kashrut.py   meat / dairy / parve heuristic
  text.py      Hebrew normalization
  guide.md     Israeli kitchen context for agents
```

Settings come from env vars with the `IRM_` prefix (see `config.py`), e.g. `IRM_DB_PATH`,
`IRM_CRAWL_CONCURRENCY`.
