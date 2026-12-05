"""SQLite + FTS5 (trigram tokenizer) recipe index.

Trigram matching is substring-based, which suits Hebrew well: a search for
"שום" also matches "והשום", "בשום" etc. without a stemmer.
"""

import time
from pathlib import Path

import aiosqlite

from .kashrut import Kashrut, classify
from .models import Recipe, RecipeHit
from .text import normalize, query_terms

_SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
    url TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    data TEXT NOT NULL,             -- full Recipe JSON
    total_time_minutes INTEGER,
    kashrut TEXT,
    fetched_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS recipes_source ON recipes(source);
CREATE VIRTUAL TABLE IF NOT EXISTS recipes_fts USING fts5(
    url UNINDEXED, title, ingredients, instructions, body, tokenize = 'trigram'
);
CREATE TABLE IF NOT EXISTS crawl_seen (
    url TEXT PRIMARY KEY,
    status TEXT NOT NULL,           -- ok | not_recipe | error
    seen_at REAL NOT NULL
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._db: aiosqlite.Connection | None = None

    async def open(self) -> "Store":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self.path)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.executescript(_SCHEMA)
        await self._db.commit()
        return self

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None

    @property
    def db(self) -> aiosqlite.Connection:
        assert self._db, "Store not opened"
        return self._db

    # ---------- writes ----------

    async def upsert(self, r: Recipe) -> None:
        kashrut = classify(r.ingredients)
        await self.db.execute(
            "INSERT OR REPLACE INTO recipes VALUES (?,?,?,?,?,?,?)",
            (r.url, r.source, r.title, r.model_dump_json(), r.total_time_minutes, kashrut, time.time()),
        )
        await self.db.execute("DELETE FROM recipes_fts WHERE url = ?", (r.url,))
        body = " ".join([r.description, " ".join(r.keywords), r.category or "", r.cuisine or ""])
        await self.db.execute(
            "INSERT INTO recipes_fts VALUES (?,?,?,?,?)",
            (
                r.url,
                normalize(r.title),
                normalize("\n".join(r.ingredients)),
                normalize("\n".join(r.instructions)),
                normalize(body),
            ),
        )
        await self.mark_seen(r.url, "ok", commit=False)
        await self.db.commit()

    async def mark_seen(self, url: str, status: str, commit: bool = True) -> None:
        await self.db.execute("INSERT OR REPLACE INTO crawl_seen VALUES (?,?,?)", (url, status, time.time()))
        if commit:
            await self.db.commit()

    async def seen_urls(self) -> set[str]:
        async with self.db.execute("SELECT url FROM crawl_seen") as cur:
            return {row[0] async for row in cur}

    # ---------- reads ----------

    async def get(self, url: str) -> Recipe | None:
        async with self.db.execute("SELECT data FROM recipes WHERE url = ?", (url,)) as cur:
            row = await cur.fetchone()
        return Recipe.model_validate_json(row[0]) if row else None

    async def search(self, query: str, **kw) -> list[RecipeHit]:
        return [
            RecipeHit(
                url=r.url,
                source=r.source,
                title=r.title,
                description=r.description[:280],
                total_time_minutes=r.total_time_minutes,
                image=r.image,
                ingredients_preview=r.ingredients[:6],
            )
            for r in await self.query(query, **kw)
        ]

    async def query(
        self,
        query: str,
        *,
        limit: int = 10,
        source: str | None = None,
        max_minutes: int | None = None,
        kashrut: Kashrut | None = None,
        exclude_ingredients: list[str] | None = None,
        weights: tuple[float, float, float, float] = (10.0, 3.0, 1.0, 1.0),
    ) -> list[Recipe]:
        """Ranked full recipes. weights = (title, ingredients, instructions, body) for bm25."""
        terms = query_terms(query)
        long_terms = [t for t in terms if len(t) >= 3]
        short_terms = [t for t in terms if len(t) < 3]

        where, params = [], []
        if long_terms:
            match = " OR ".join('"' + t.replace('"', '""') + '"' for t in long_terms)
            # Title hits weigh most, then ingredients, then body.
            sql = "SELECT r.data FROM recipes_fts f JOIN recipes r ON r.url = f.url WHERE recipes_fts MATCH ?"
            params.append(match)
            order = " ORDER BY bm25(recipes_fts, 0, {}, {}, {}, {})".format(*weights)
        else:
            sql = "SELECT r.data FROM recipes_fts f JOIN recipes r ON r.url = f.url WHERE 1=1"
            order = " ORDER BY r.fetched_at DESC"
        for t in short_terms:  # trigram can't match <3 chars; fall back to LIKE
            where.append("(f.title LIKE ? OR f.ingredients LIKE ? OR f.instructions LIKE ?)")
            params += [f"%{t}%"] * 3
        if source:
            where.append("r.source = ?")
            params.append(source)
        if max_minutes:
            where.append("r.total_time_minutes IS NOT NULL AND r.total_time_minutes <= ?")
            params.append(max_minutes)
        if kashrut:
            where.append("r.kashrut = ?")
            params.append(kashrut)
        for ing in exclude_ingredients or []:
            where.append("f.ingredients NOT LIKE ?")
            params.append(f"%{normalize(ing)}%")

        sql += "".join(f" AND {w}" for w in where) + order + " LIMIT ?"
        params.append(limit)

        async with self.db.execute(sql, params) as cur:
            rows = await cur.fetchall()
        return [Recipe.model_validate_json(data) for (data,) in rows]

    async def stats(self) -> dict[str, int]:
        async with self.db.execute("SELECT source, COUNT(*) FROM recipes GROUP BY source") as cur:
            return {row[0]: row[1] async for row in cur}
