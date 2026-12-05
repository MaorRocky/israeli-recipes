"""Grounding context for cooking *questions* (not just recipe lookup).

Given a question like "כמה זמן אופים פרגיות בתנור?", find the recipes that talk
about it, pull out the specific lines that answer it, and summarize what the
Israeli blogs agree on (oven temperatures, cooking times) across recipes.
"""

import re
from statistics import median

from pydantic import BaseModel, Field

from .models import Recipe
from .store import Store
from .text import normalize, query_terms

# Question words / fillers that would only add noise to the search.
_STOP = {
    normalize(w)
    for w in (
        "איך מה מתי למה כמה איזה איזו אילו האם אפשר צריך רוצה להכין מכינים עושים "
        "את של עם על לא כן או גם זה זו יש אין הכי טוב כדי בשביל אני אנחנו לי שלי "
        "מתכון מתכונים how what when why which can should the a an to of for with in is"
    ).split()
}

_TEMP = re.compile(r"(\d{2,3})\s*(?:°|מעלות)")
_MINUTES = re.compile(r"(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?\s*(?:דקות|דק'|minutes|min)")
_HOURS = re.compile(r"(\d(?:\.\d)?|חצי|שעה)\s*(?:שעות|שעה)")


class Snippet(BaseModel):
    title: str
    url: str
    source: str
    lines: list[str] = Field(description="Lines from this recipe that are relevant to the question")


class Consensus(BaseModel):
    recipes_considered: int
    oven_temp_c: dict[str, int] | None = Field(None, description="min/median/max °C mentioned")
    minutes_mentioned: dict[str, int] | None = Field(None, description="min/median/max minutes mentioned")
    common_ingredients: list[str] = Field(default_factory=list)


class QuestionContext(BaseModel):
    question: str
    search_terms: list[str]
    snippets: list[Snippet]
    consensus: Consensus
    guidance: str


def _terms(question: str) -> list[str]:
    return [t for t in query_terms(question) if t not in _STOP and len(t) >= 2]


def _sentences(step: str, max_len: int = 240) -> list[str]:
    """Some blogs (e.g. Foody) put a whole method in one paragraph: split it into sentences."""
    if len(step) <= max_len:
        return [step]
    return [p.strip() for p in re.split(r"(?<=[.!?:])\s+", step.replace("\xa0", " ")) if p.strip()]


def _relevant_lines(r: Recipe, terms: list[str], max_lines: int) -> list[str]:
    scored = []
    steps = [part for step in r.instructions for part in _sentences(step)]
    for i, line in enumerate(r.ingredients + steps):
        n = normalize(line)
        score = sum(1 for t in terms if t in n)
        # Lines with temperatures/times are usually the "how" a question asks about.
        if _TEMP.search(line) or _MINUTES.search(line):
            score += 0.5
        if score >= 1:
            scored.append((score, i, line.strip()))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [line for _, _, line in sorted(scored[:max_lines], key=lambda x: x[1])]


def _coverage(r: Recipe, terms: list[str]) -> int:
    """How many distinct question terms (merging prefix variants) the recipe mentions."""
    text = normalize(" ".join([r.title, *r.ingredients, *r.instructions]))
    groups: dict[str, bool] = {}
    for t in terms:
        root = next((g for g in groups if t in g or g in t), t)
        groups[root] = groups.get(root, False) or t in text
    return sum(groups.values())


def _most_relevant(recipes: list[Recipe], terms: list[str]) -> list[Recipe]:
    """Drop recipes that only matched a generic word (e.g. "אופים") of a multi-term question."""
    if not recipes or len(terms) < 2:
        return recipes
    scored = [(_coverage(r, terms), i, r) for i, r in enumerate(recipes)]
    best = max(c for c, _, _ in scored)
    keep = [(c, i, r) for c, i, r in scored if c >= max(1, best * 0.6)]
    return [r for _, _, r in sorted(keep, key=lambda x: (-x[0], x[1]))]


_QTY_WORDS = {
    normalize(w)
    for w in (
        'כוס כוסות כף כפות כפית כפיות גרם גר ק"ג קג מ"ל מל ליטר יחידה יחידות שן שיני חבילה חבילת '
        "קורט מעט חופן צרור חצי רבע שליש שלושת שני שתי אחד אחת ושליש וחצי ורבע גדושה גדושות מלאה "
        "מלאות שטוחה גדול גדולה גדולים גדולות בינוני בינונית בינוניים קטן קטנה קטנים קטנות "
        "טרי טרייה טריים קצוץ קצוצה קצוצים קצוצות פרוס פרוסה M L XL"
    ).split()
}


def ingredient_name(line: str) -> str | None:
    """Rough ingredient name: drop quantities, units, sizes and parentheticals."""
    if line.rstrip().endswith(":") or "תבנית" in line:
        return None  # section headers ("לבצק:") and equipment
    line = re.sub(r"\([^)]*\)?", " ", line.split(",")[0])
    words = [
        w for w in re.findall(r"[^\s\d/.\-–½¼¾%]+", line) if normalize(w) not in _QTY_WORDS and len(w) > 1
    ]
    return " ".join(words[:2]) or None


def _stats(values: list[int]) -> dict[str, int] | None:
    if not values:
        return None
    return {"min": min(values), "median": int(median(values)), "max": max(values)}


def _consensus(recipes: list[Recipe]) -> Consensus:
    temps, minutes, ingredient_counts = [], [], {}
    for r in recipes:
        text = "\n".join(r.instructions)
        temps += [int(t) for t in _TEMP.findall(text) if 100 <= int(t) <= 300]
        for lo, hi in _MINUTES.findall(text):
            minutes.append(int(hi or lo))
        for h in _HOURS.findall(text):
            minutes.append(30 if h == "חצי" else 60 if h == "שעה" else int(float(h) * 60))
        for ing in r.ingredients:
            if (name := ingredient_name(ing)) is not None:
                ingredient_counts[name] = ingredient_counts.get(name, 0) + 1
    common = [k for k, v in sorted(ingredient_counts.items(), key=lambda kv: -kv[1]) if v >= 2][:12]
    return Consensus(
        recipes_considered=len(recipes),
        oven_temp_c=_stats(temps),
        minutes_mentioned=_stats(minutes),
        common_ingredients=common,
    )


async def question_context(
    store: Store, question: str, max_recipes: int = 8, lines_per_recipe: int = 5
) -> QuestionContext:
    terms = _terms(question)
    # Instructions weigh more here: questions are usually about technique, not dish names.
    candidates = await store.query(
        " ".join(terms) or question, limit=max_recipes * 3, weights=(4.0, 3.0, 5.0, 1.0)
    )
    recipes = _most_relevant(candidates, terms)[:max_recipes]
    snippets = [
        Snippet(title=r.title, url=r.url, source=r.source, lines=lines)
        for r in recipes
        if (lines := _relevant_lines(r, terms, lines_per_recipe))
    ]
    return QuestionContext(
        question=question,
        search_terms=terms,
        snippets=snippets,
        consensus=_consensus(recipes),
        guidance=(
            "Answer from these Israeli-blog excerpts. Prefer what most recipes agree on, mention "
            "the range when they differ, cite 1–3 source URLs, and use Israeli ingredients and °C. "
            "If snippets are empty or off-topic, say so and answer from general knowledge."
        ),
    )
