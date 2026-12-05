"""Heuristic meat / dairy / parve classification from Hebrew ingredient lines."""

import re
from typing import Literal

from .text import normalize

Kashrut = Literal["meat", "dairy", "parve", "mixed"]

_P = "[והבלמשכ]?"  # optional glued prefix
_END = r"(?=$|[\s,.;:()\-])"


def _rx(words: list[str]) -> re.Pattern[str]:
    alts = "|".join(normalize(w) for w in words)
    return re.compile(rf"(?:^|[\s(]){_P}(?:{alts}){_END}")


_DAIRY = _rx(
    [
        "חלב",
        "חמאה",
        "גבינה",
        "גבינת",
        "גבינות",
        "שמנת",
        "יוגורט",
        "לבנה",
        "לבנה",
        "קוטג'",
        "קוטג",
        "מוצרלה",
        "פרמזן",
        "צהובה",
        "בולגרית",
        "פטה",
        "ריקוטה",
        "מסקרפונה",
        "שמנת חמוצה",
        "רוויון",
        "גאודה",
        "חלבי",
        "butter",
        "cream",
        "milk",
        "cheese",
    ]
)
_MEAT = _rx(
    [
        "בשר",
        "עוף",
        "עופות",
        "חזה",
        "שוקיים",
        "כרעיים",
        "פרגית",
        "פרגיות",
        "כנפיים",
        "הודו",
        "כבש",
        "טלה",
        "בקר",
        "אנטריקוט",
        "צלעות",
        "שניצל",
        "נקניק",
        "נקניקיות",
        "קבב",
        "המבורגר",
        "כבד",
        "קציצות בשר",
        "אסאדו",
        "שווארמה",
        "פסטרמה",
        "beef",
        "chicken",
    ]
)
# Plant-based look-alikes that should not count as dairy.
_PARVE_EXCEPTIONS = re.compile(
    normalize(
        r"חלב (?:קוקוס|שקדים|סויה|שיבולת|אורז)|חמאת (?:בוטנים|שקדים|קקאו)|"
        r"צמחי|טבעוני|פרווה"
    )
)


def classify(ingredients: list[str]) -> Kashrut:
    dairy = meat = False
    for line in ingredients:
        n = normalize(line)
        if _PARVE_EXCEPTIONS.search(n):
            continue
        dairy = dairy or bool(_DAIRY.search(n))
        meat = meat or bool(_MEAT.search(n))
    if dairy and meat:
        return "mixed"
    return "dairy" if dairy else "meat" if meat else "parve"
