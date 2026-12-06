#!/usr/bin/env python3
"""Turn a planned menu into a checked, scaled, merged shopping list.

Reads a menu JSON file (see references/menu-json.md), then:
  1. checks kashrut (meat / dairy / parve) and Pesach chametz across the menu,
  2. scales every recipe to the number of guests,
  3. merges the same ingredient across dishes and converts units,
  4. sets aside what the user already has at home,
  5. groups the rest by supermarket section.

Standard library only, no network access.

Usage:
  python3 shopping_list.py menu.json              # Markdown for the user
  python3 shopping_list.py menu.json --json       # machine-readable result
  python3 shopping_list.py menu.json --out list.md

Exit codes: 0 = OK (warnings possible), 2 = blocking check failed (fix the menu
and run again), 1 = the input file is invalid.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass, field

# ---------------------------------------------------------------- text helpers

_NIQQUD = re.compile(r"[֑-ׇ]")
_FINALS = str.maketrans("ךםןףץ", "כמנפצ")
_PREFIXES = "והבלמשכ"


def norm(text: str) -> str:
    """Normalize Hebrew/English text for matching: no niqqud, no final letters, lowercase."""
    text = unicodedata.normalize("NFKC", text or "")
    text = _NIQQUD.sub("", text).replace("״", '"').replace("׳", "'")
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text.translate(_FINALS)


def _has_word(text: str, words: list[str]) -> str | None:
    """Return the first word found as a whole word (allowing one glued Hebrew prefix)."""
    t = " " + norm(text) + " "
    for w in words:
        nw = norm(w)
        if re.search(rf"(?:^|[\s(,./-])[{_PREFIXES}]?{re.escape(nw)}(?=$|[\s),./-])", t):
            return w
    return None


# ------------------------------------------------------------------ units

# unit -> (dimension, factor to base unit). Base units: g, ml, unit.
UNITS: dict[str, tuple[str, float]] = {}


def _units(names: str, dim: str, factor: float) -> None:
    for n in names.split("|"):
        UNITS[norm(n)] = (dim, factor)


_units('g|gr|gram|grams|גרם|גר|ג\'|ג', "mass", 1)
_units('kg|kilo|ק"ג|קג|קילו|קילוגרם', "mass", 1000)
_units("oz|ounce|ounces", "mass", 28.35)
_units("lb|lbs|pound|pounds", "mass", 453.6)
_units('ml|מ"ל|מל|מיליליטר', "volume", 1)
_units("l|liter|litre|ליטר|ליטרים", "volume", 1000)
_units("cup|cups|כוס|כוסות", "volume", 240)
_units("tbsp|tablespoon|tablespoons|כף|כפות", "volume", 15)
_units("tsp|teaspoon|teaspoons|כפית|כפיות", "volume", 5)
_units("|unit|units|pc|pcs|יחידה|יחידות|יח'|יח", "count", 1)
_units("clove|cloves|שן|שיני|שיניים", "count", 1)  # garlic cloves, see GARLIC below
_units("head|heads|ראש|ראשים|ראשי", "count", 1)
_units("bunch|bunches|צרור|צרורות|אגד|אגודה", "bunch", 1)
_units("pack|package|packages|חבילה|חבילות|אריזה|אריזות|קופסה|קופסאות|פחית|פחיות|שקית|שקיות", "pack", 1)

# Items bought by the head/bulb rather than by the clove.
GARLIC_CLOVES_PER_HEAD = 10
# Fresh herbs measured in cups or spoons are bought by the bunch: about 2 cups of leaves each.
ML_PER_BUNCH = 480
# Lemon juice measured by volume is bought as lemons: about 3 tablespoons each.
ML_JUICE_PER_LEMON = 45
# Dry goods measured by volume are sold by weight: grams per ml (1 cup = 240 ml).
DENSITY_G_PER_ML: list[tuple[list[str], float]] = [
    (["אבקת סוכר", "powdered sugar"], 120 / 240),
    (["סוכר חום", "brown sugar"], 220 / 240),
    (["קמח מצה"], 120 / 240),
    (["קמח", "flour"], 140 / 240),
    (["סוכר", "sugar"], 200 / 240),
    (["אורז", "rice"], 200 / 240),
    (["עדשים", "lentils"], 200 / 240),
    (["בורגול", "קוסקוס", "קינואה", "bulgur", "couscous", "quinoa"], 180 / 240),
    (["פתיתים"], 170 / 240),
    (["שיבולת שועל", "oats"], 90 / 240),
    (["קקאו", "cocoa"], 100 / 240),
    (["פירורי לחם", "פנקו", "breadcrumbs"], 110 / 240),
    (["שקדים", "אגוזים", "אגוזי מלך", "פקאן", "almonds", "walnuts"], 140 / 240),
    (["צימוקים", "raisins"], 150 / 240),
    (["שוקולד צ'יפס", "chocolate chips"], 170 / 240),
    (["קוקוס טחון", "desiccated coconut"], 80 / 240),
    (["חומוס יבש", "שעועית יבשה"], 200 / 240),
]
DRIED = ["מיובש", "מיובשת", "מיובשים", "יבש", "יבשה", "dried"]


def density_for(item: str) -> float | None:
    for words, d in DENSITY_G_PER_ML:
        if _has_word(item, words):
            return d
    return None


# ------------------------------------------------------- supermarket sections

SECTION_ORDER = [
    "ירקות ופירות",
    "עשבי תיבול",
    "סלטים ומוכנים",
    "בשר ועוף",
    "דגים",
    "מוצרי חלב וביצים",
    "לחם ומאפים",
    "מזווה ויבשים",
    "תבלינים ורטבים",
    "קפואים",
    "שתייה ויין",
    "אחר",
]

SECTION_WORDS: dict[str, list[str]] = {
    "סלטים ומוכנים": ["מוכן", "מוכנה", "מוכנים", "קנוי", "קנויה", "ממרח חומוס", "סלט חומוס", "מטבוחה", "סלט חצילים", "טחינה מוכנה", "גפילטע", "store-bought"],
    "עשבי תיבול": ["פטרוזיליה", "כוסברה", "שמיר", "נענע", "בזיליקום", "רוזמרין", "טימין", "בצל ירוק", "עירית", "מרווה", "אורגנו טרי"],
    "בשר ועוף": ["עוף", "עופות", "פרגיות", "פרגית", "חזה עוף", "שוקיים", "כרעיים", "כנפיים", "הודו", "בשר", "בקר", "טחון", "אסאדו", "צלעות", "כתף", "שייטל", "אנטריקוט", "כבש", "טלה", "נקניק", "נקניקיות", "פסטרמה", "כבד", "קבב", "המבורגר", "chicken", "beef", "lamb"],
    "דגים": ["דג", "דגים", "סלמון", "דניס", "לברק", "אמנון", "מושט", "טונה", "בורי", "fish", "salmon"],
    "מוצרי חלב וביצים": ["ביצים", "ביצה", "חלב", "חמאה", "גבינה", "גבינת", "שמנת", "יוגורט", "לבנה", "קוטג'", "ריקוטה", "מוצרלה", "פרמזן", "בולגרית", "פטה", "צפתית", "egg", "eggs", "milk", "butter", "cream", "cheese", "yogurt"],
    "לחם ומאפים": ["חלה", "חלות", "לחם", "פיתה", "פיתות", "לחמניות", "בגט", "מצה", "מצות", "בצק עלים", "בצק פילו", "challah", "bread"],
    "קפואים": ["קפוא", "קפואה", "קפואים", "אפונה קפואה", "frozen"],
    "שתייה ויין": ["יין", "מיץ ענבים", "מים מינרליים", "סודה", "wine"],
    "תבלינים ורטבים": ["מלח", "פלפל שחור", "פפריקה", "כמון", "כורכום", "בהרט", "ראס אל חנות", "זעתר", "סומק", "קינמון", "הל", "ציפורן", "אגוז מוסקט", "חוואיג'", "אבקת מרק", "סויה", "רוטב", "חרדל", "קטשופ", "מיונז", "סילאן", "דבש", "חומץ", "אריסה", "סחוג", "טחינה", "תמצית וניל", "וניל", "רסק עגבניות"],
    "מזווה ויבשים": ["קמח", "סוכר", "אורז", "פסטה", "פתיתים", "בורגול", "קוסקוס", "קינואה", "עדשים", "חומוס יבש", "שעועית", "שמן", "שמן זית", "אבקת אפייה", "סודה לשתייה", "שמרים", "קורנפלור", "שקדים", "אגוזים", "אגוזי מלך", "צימוקים", "תמרים", "שוקולד", "קקאו", "קוקוס", "פירורי לחם", "פנקו", "קמח מצה", "שקדי מרק", "שימורים", "חלב קוקוס", "קרם קוקוס", "עגבניות מרוסקות", "זיתים", "מלפפון חמוץ", "פלפלים קלויים", "flour", "sugar", "rice", "oil"],
    "ירקות ופירות": ["בצל", "שום", "עגבניה", "עגבניות", "עגבניות שרי", "מלפפון", "מלפפונים", "גזר", "תפוח אדמה", "תפוחי אדמה", "בטטה", "בטטות", "קישוא", "קישואים", "חציל", "חצילים", "פלפל", "גמבה", "כרוב", "כרובית", "ברוקולי", "חסה", "סלק", "דלעת", "פטריות", "תרד", "כרישה", "סלרי", "שומר", "קולרבי", "צנונית", "צנוניות", "אבוקדו", "לימון", "לימונים", "תפוז", "תפוזים", "תפוח", "תפוחים", "אגס", "אגסים", "בננה", "בננות", "תות", "תותים", "רימון", "ענבים", "מנגו", "אבטיח", "ג'ינג'ר", "צ'ילי", "onion", "garlic", "tomato", "potato", "lemon"],
}

# Checked in this order so "בצל ירוק" lands in herbs, "חלב קוקוס" in pantry, etc.
SECTION_PRIORITY = ["סלטים ומוכנים", "עשבי תיבול", "קפואים", "מזווה ויבשים", "תבלינים ורטבים", "דגים", "בשר ועוף", "מוצרי חלב וביצים", "לחם ומאפים", "שתייה ויין", "ירקות ופירות"]


def section_for(item: str) -> str:
    if _has_word(item, DRIED) and _has_word(item, SECTION_WORDS["עשבי תיבול"]):
        return "תבלינים ורטבים"
    for sec in SECTION_PRIORITY:
        if _has_word(item, SECTION_WORDS[sec]):
            return sec
    return "אחר"


# ---------------------------------------------------------------- kashrut

DAIRY = ["חלב", "חמאה", "גבינה", "גבינת", "גבינות", "שמנת", "שמנת מתוקה", "שמנת חמוצה", "יוגורט", "לבנה", "קוטג'", "ריקוטה", "מוצרלה", "פרמזן", "בולגרית", "פטה", "צפתית", "מסקרפונה", "רוויון", "חלבי", "butter", "cream", "milk", "cheese", "yogurt"]
MEAT = ["בשר", "עוף", "עופות", "פרגיות", "פרגית", "חזה עוף", "שוקיים", "כרעיים", "כנפיים", "הודו", "בקר", "טחון", "אסאדו", "צלעות", "שייטל", "אנטריקוט", "כבש", "טלה", "נקניק", "נקניקיות", "פסטרמה", "כבד", "קבב", "המבורגר", "ציר עוף", "אבקת מרק עוף", "chicken", "beef", "lamb", "turkey"]
FISH = ["דג", "דגים", "סלמון", "דניס", "לברק", "אמנון", "מושט", "טונה", "בורי", "fish", "salmon", "tuna"]
# Plant-based look-alikes that are parve despite a dairy word.
PARVE_LOOKALIKES = ["חלב קוקוס", "חלב שקדים", "חלב סויה", "חלב שיבולת שועל", "חלב אורז", "שמנת צמחית", "חמאת בוטנים", "חמאת שקדים", "חמאת קקאו", "גבינה טבעונית", "גבינה צמחית", "פרווה", "צמחי", "טבעוני", "coconut milk", "almond milk", "oat milk"]

CHAMETZ = ["קמח", "לחם", "פיתה", "חלה", "פסטה", "פתיתים", "בורגול", "קוסקוס", "שמרים", "פירורי לחם", "פנקו", "שיבולת שועל", "בצק עלים", "בצק פילו", "flour", "bread", "pasta"]
PESACH_OK = ["קמח מצה", "קמח תפוחי אדמה", "קמח שקדים", "קמח קוקוס", "מצה", "מצות", "כשר לפסח"]
KITNIYOT = ["אורז", "עדשים", "חומוס", "שעועית", "תירס", "אפונה", "סויה", "שומשום", "טחינה", "קטניות"]


def classify(ingredients: list[str]) -> set[str]:
    kinds: set[str] = set()
    for ing in ingredients:
        if _has_word(ing, PARVE_LOOKALIKES):
            continue
        if _has_word(ing, DAIRY):
            kinds.add("dairy")
        if _has_word(ing, MEAT):
            kinds.add("meat")
        if _has_word(ing, FISH):
            kinds.add("fish")
    return kinds


# ------------------------------------------------------------- data model


@dataclass
class Line:
    item: str
    dim: str
    base_qty: float | None  # in g / ml / units; None = "to taste"
    dishes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    servings: float = 0
    dishes: list[dict] = field(default_factory=list)
    sections: dict[str, list[dict]] = field(default_factory=dict)
    at_home: list[dict] = field(default_factory=list)


# ----------------------------------------------------------- core logic


def servings_needed(guests: dict) -> float:
    adults = float(guests.get("adults", 0) or 0)
    kids = float(guests.get("kids", 0) or 0)
    kid_factor = float(guests.get("kid_portion", 0.5))
    return adults + kids * kid_factor


def _parse_qty(value) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", ".")
    s = {"½": "0.5", "¼": "0.25", "¾": "0.75", "חצי": "0.5", "רבע": "0.25"}.get(s, s)
    m = re.fullmatch(r"(\d+)\s+(\d+)/(\d+)", s)
    if m:
        return int(m[1]) + int(m[2]) / int(m[3])
    m = re.fullmatch(r"(\d+)/(\d+)", s)
    if m:
        return int(m[1]) / int(m[2])
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", s)  # a range: take the top
    if m:
        return float(m[2])
    return float(s)


def item_key(item: str) -> str:
    """Merge key: normalized name without parenthetical notes."""
    return norm(re.sub(r"\([^)]*\)", "", item)).strip(" ,.")


def plan(menu: dict) -> Result:
    res = Result()
    if not menu.get("dishes"):
        raise ValueError("menu has no dishes")
    res.servings = servings_needed(menu.get("guests", {}))
    if res.servings <= 0:
        raise ValueError("guests must include at least one adult or kid")

    meal = (menu.get("kashrut") or "").lower()  # meat | dairy | parve | none
    pesach = bool(menu.get("pesach"))
    avoid_kitniyot = bool(menu.get("avoid_kitniyot"))

    lines: dict[tuple[str, str], Line] = {}
    meal_kinds: set[str] = set()

    for dish in menu["dishes"]:
        name = dish.get("name", "?")
        ings = dish.get("ingredients") or []
        serves = float(dish.get("serves") or 0)
        if serves <= 0:
            raise ValueError(f"dish '{name}' needs a positive 'serves'")
        if dish.get("batches"):
            factor = float(dish["batches"])  # cakes, challah: make whole recipes, do not scale
        elif dish.get("portions"):
            factor = float(dish["portions"]) / serves  # a dish only some guests eat
        else:
            factor = res.servings / serves
        texts = [i.get("item", "") for i in ings]
        kinds = classify(texts)
        meal_kinds |= kinds - {"fish"}
        label = "בשרי" if "meat" in kinds else "חלבי" if "dairy" in kinds else "פרווה"
        res.dishes.append({"name": name, "course": dish.get("course", ""), "source": dish.get("source", ""),
                           "kashrut": label, "scale": round(factor, 2)})

        if meal and meal != "none":
            if {"meat", "dairy"} <= kinds:
                res.errors.append(f"'{name}' mixes meat and dairy in one dish.")
            elif meal == "meat" and "dairy" in kinds:
                res.errors.append(f"'{name}' is dairy but the meal is meat. Swap it for a parve version.")
            elif meal == "dairy" and "meat" in kinds:
                res.errors.append(f"'{name}' has meat but the meal is dairy.")
            elif meal == "parve" and kinds & {"meat", "dairy"}:
                res.errors.append(f"'{name}' is not parve but the meal should be parve.")
            if {"fish", "meat"} <= kinds:
                res.warnings.append(f"'{name}' cooks fish together with meat, which many kosher cooks avoid.")
        if pesach:
            for t in texts:
                if _has_word(t, PESACH_OK):
                    continue
                if hit := _has_word(t, CHAMETZ):
                    res.errors.append(f"'{name}' uses '{t}' ({hit}), which is chametz on Pesach.")
                elif avoid_kitniyot and (hit := _has_word(t, KITNIYOT)):
                    res.warnings.append(f"'{name}' uses '{t}' ({hit}), which is kitniyot.")

        for ing in ings:
            item = (ing.get("item") or "").strip()
            if not item:
                continue
            unit = norm(ing.get("unit") or "")
            qty = _parse_qty(ing.get("qty"))
            if unit not in UNITS:
                res.warnings.append(f"Unknown unit '{ing.get('unit')}' for '{item}' in '{name}'; counted as units.")
                dim, f = "count", 1.0
            else:
                dim, f = UNITS[unit]
            if item_key(item) in (norm("שום"), "garlic"):
                if unit in {norm(u) for u in ("שן", "שיני", "שיניים", "clove", "cloves")}:
                    dim, f = "garlic", 1.0
                elif unit in {norm(u) for u in ("ראש", "ראשים", "ראשי", "head", "heads")}:
                    dim, f = "garlic", float(GARLIC_CLOVES_PER_HEAD)
            if dim == "volume":
                if section_for(item) == "עשבי תיבול":
                    dim, f = "bunch", f / ML_PER_BUNCH
                elif _has_word(item, ["מיץ לימון", "lemon juice"]):
                    item, dim, f = "לימון", "count", f / ML_JUICE_PER_LEMON
                elif (d := density_for(item)) is not None:
                    dim, f = "mass", f * d
            base = None if qty is None else qty * f * factor
            key = (item_key(item), dim)
            line = lines.get(key)
            if line is None:
                line = lines[key] = Line(item=re.sub(r"\([^)]*\)", "", item).strip(), dim=dim, base_qty=base)
            elif base is not None:
                line.base_qty = (line.base_qty or 0) + base
            if name not in line.dishes:
                line.dishes.append(name)
            if ing.get("note"):
                line.notes.append(str(ing["note"]))

    # "salt, to taste" in one dish and "salt, 2 tbsp" in another are one line.
    for key, line in list(lines.items()):
        if line.base_qty is not None:
            continue
        other = next((l for k, l in lines.items() if k[0] == key[0] and l.base_qty is not None), None)
        if other:
            other.dishes += [d for d in line.dishes if d not in other.dishes]
            other.notes += line.notes + ["וגם לפי הטעם"]
            del lines[key]

    if meal == "meat" and "dairy" in meal_kinds and not any("dairy" in e for e in res.errors):
        res.errors.append("The menu mixes dairy into a meat meal.")

    pantry = [p if isinstance(p, str) else p.get("item", "") for p in menu.get("pantry", [])]
    pantry_keys = [item_key(p) for p in pantry if p]

    for line in lines.values():
        entry = {"item": line.item, "amount": fmt_amount(line), "dishes": line.dishes}
        if line.notes:
            seen: dict[str, str] = {}
            for n in line.notes:
                seen.setdefault(norm(n), n.strip())
            entry["notes"] = list(seen.values())
        k = item_key(line.item)
        # "מלח" at home covers "מלח גס"; "שמן זית" at home does not cover plain "שמן".
        if any(pk and (pk == k or _has_word(k, [pk])) for pk in pantry_keys):
            res.at_home.append(entry)
            continue
        res.sections.setdefault(section_for(line.item), []).append(entry)

    res.sections = {s: sorted(res.sections[s], key=lambda e: norm(e["item"])) for s in SECTION_ORDER if s in res.sections}
    return res


def _nice(x: float) -> str:
    return str(int(x)) if abs(x - round(x)) < 1e-9 else f"{x:.1f}".rstrip("0").rstrip(".")


def fmt_amount(line: Line) -> str:
    q = line.base_qty
    if q is None:
        return "לפי הטעם"
    if line.dim == "mass":
        if q >= 1000:
            return f'{_nice(math.ceil(q / 100) / 10)} ק"ג'
        return f"{int(math.ceil(q / 50) * 50)} גרם"
    if line.dim == "volume":
        if q >= 1000:
            return f"{_nice(math.ceil(q / 100) / 10)} ליטר"
        if q < 30:
            spoons = q / 15
            if spoons >= 1:
                n = math.ceil(spoons * 2) / 2
                return "כף אחת" if n == 1 else f"{_nice(n)} כפות"
            n = math.ceil(q / 5)
            return "כפית אחת" if n == 1 else f"{n} כפיות"
        return f'{int(math.ceil(q / 10) * 10)} מ"ל'
    if line.dim == "garlic":
        heads = max(1, math.ceil(q / GARLIC_CLOVES_PER_HEAD))
        cloves = int(math.ceil(q))
        return f"ראש שום אחד ({cloves} שיניים)" if heads == 1 else f"{heads} ראשי שום ({cloves} שיניים)"
    n = int(math.ceil(q - 1e-9))
    if line.dim == "bunch":
        return "צרור אחד" if n == 1 else f"{n} צרורות"
    if line.dim == "pack":
        return "חבילה אחת" if n == 1 else f"{n} חבילות"
    return "יחידה אחת" if n == 1 else f"{n} יחידות"


# --------------------------------------------------------------- output


def to_markdown(res: Result, menu: dict) -> str:
    out: list[str] = []
    title = menu.get("title") or "רשימת קניות"
    out.append(f"# {title}")
    g = menu.get("guests", {})
    out.append(f"{_nice(res.servings)} מנות ({g.get('adults', 0)} מבוגרים, {g.get('kids', 0)} ילדים)")
    out.append("")
    if res.errors:
        out.append("## ⛔ בעיות שצריך לתקן")
        out += [f"- {e}" for e in res.errors] + [""]
    if res.warnings:
        out.append("## ⚠️ לתשומת לב")
        out += [f"- {w}" for w in res.warnings] + [""]
    out.append("## התפריט")
    for d in res.dishes:
        src = f" ([מתכון]({d['source']}))" if d["source"] else ""
        out.append(f"- {d['name']} · {d['kashrut']}{src}")
    out.append("")
    out.append("## רשימת קניות")
    for sec, items in res.sections.items():
        out.append(f"### {sec}")
        for e in items:
            note = f" ({'; '.join(e['notes'])})" if e.get("notes") else ""
            out.append(f"- [ ] {e['item']}: {e['amount']}{note}")
        out.append("")
    if res.at_home:
        out.append("## כבר יש בבית (לוודא שיש מספיק)")
        out += [f"- {e['item']}: {e['amount']}" for e in sorted(res.at_home, key=lambda e: norm(e["item"]))]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("menu", help="path to menu.json")
    ap.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    ap.add_argument("--out", help="also write the Markdown to this file")
    args = ap.parse_args(argv)
    try:
        with open(args.menu, encoding="utf-8") as f:
            menu = json.load(f)
        res = plan(menu)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    md = to_markdown(res, menu)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(md)
    if args.json:
        print(json.dumps({"errors": res.errors, "warnings": res.warnings, "servings": res.servings,
                          "dishes": res.dishes, "sections": res.sections, "at_home": res.at_home},
                         ensure_ascii=False, indent=2))
    else:
        print(md)
    return 2 if res.errors else 0


if __name__ == "__main__":
    sys.exit(main())
