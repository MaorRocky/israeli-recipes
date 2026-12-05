"""Adapt a (usually American/European) recipe to an Israeli kitchen:
metric units, Celsius, and ingredients as they're sold in Israeli supermarkets."""

import re
from fractions import Fraction

from pydantic import BaseModel, Field

# English ingredient -> (Israeli equivalent, note)
SUBSTITUTIONS: dict[str, tuple[str, str]] = {
    "heavy cream": ("שמנת מתוקה 32% (טרה/תנובה)", ""),
    "whipping cream": ("שמנת מתוקה 32%", ""),
    "half-and-half": ("חצי שמנת מתוקה + חצי חלב 3%", "אין half-and-half בארץ"),
    "sour cream": ("שמנת חמוצה 15% או 27%", ""),
    "cream cheese": ("גבינת שמנת / פילדלפיה", "לעוגות גבינה: גבינה לבנה 5% + שמנת מתוקה"),
    "cottage cheese": ("קוטג' 5%", ""),
    "ricotta": ("ריקוטה, או גבינה לבנה 9% מסוננת", ""),
    "buttermilk": ("רוויון או לבן", "או חלב + כף לימון, 10 דק'"),
    "greek yogurt": ("יוגורט יווני / יופלה GO", ""),
    "all-purpose flour": ("קמח לבן (קמח חיטה)", ""),
    "bread flour": ("קמח לחם / קמח מנופה 'מיוחד ללחם'", ""),
    "cake flour": ("קמח לבן + קורנפלור (2 כפות לכוס)", ""),
    "self-rising flour": ("קמח תופח", ""),
    "baking soda": ("סודה לשתייה", ""),
    "baking powder": ("אבקת אפייה", "שקית = ~10 גרם"),
    "powdered sugar": ("אבקת סוכר", ""),
    "confectioners' sugar": ("אבקת סוכר", ""),
    "brown sugar": ("סוכר חום / דמררה", ""),
    "corn syrup": ("סילאן או גלוקוזה", "סילאן משנה טעם"),
    "molasses": ("סילאן", ""),
    "cornstarch": ("קורנפלור", ""),
    "scallions": ("בצל ירוק", ""),
    "green onions": ("בצל ירוק", ""),
    "cilantro": ("כוסברה", ""),
    "eggplant": ("חציל", ""),
    "zucchini": ("קישוא", ""),
    "bell pepper": ("פלפל גמבה", ""),
    "ground beef": ("בשר בקר טחון", ""),
    "chicken thighs": ("פרגיות / ירכיים", ""),
    "bacon": ("פסטרמה / כתף מעושנת", "חלופה כשרה"),
    "pancetta": ("פסטרמה מעושנת", "חלופה כשרה"),
    "kosher salt": ("מלח גס", ""),
    "chickpeas": ("חומוס (גרגירים)", ""),
    "tahini": ("טחינה גולמית", ""),
    "phyllo": ("בצק פילו / בצק פריך דק", ""),
    "puff pastry": ("בצק עלים", ""),
    "stick of butter": ("113 גרם חמאה (~חצי חבילה של 200 ג')", ""),
}

_UNIT_ML = {
    "cup": 240,
    "cups": 240,
    "tablespoon": 15,
    "tablespoons": 15,
    "tbsp": 15,
    "teaspoon": 5,
    "teaspoons": 5,
    "tsp": 5,
    "fl oz": 30,
}
_UNIT_G = {
    "oz": 28.35,
    "ounce": 28.35,
    "ounces": 28.35,
    "lb": 453.6,
    "lbs": 453.6,
    "pound": 453.6,
    "pounds": 453.6,
}
_HEB_UNIT = {"cup": "כוס", "tablespoon": "כף", "teaspoon": "כפית"}

_NUM = r"(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
_QTY_UNIT = re.compile(
    rf"{_NUM}\s*(fl oz|cups?|tablespoons?|tbsp|teaspoons?|tsp|ounces?|oz|lbs?|pounds?)\b",
    re.IGNORECASE,
)
_FAHRENHEIT = re.compile(r"(\d{3})\s*°?\s*(?:degrees\s*)?F\b", re.IGNORECASE)
_INCH = re.compile(rf"{_NUM}[\s-]*(?:inch(?:es)?|in\.|\")", re.IGNORECASE)


def _num(s: str) -> float:
    return float(sum(Fraction(p) for p in s.split()))


def _fmt(x: float) -> str:
    return str(round(x)) if x >= 10 else f"{x:.1f}".rstrip("0").rstrip(".")


def f_to_c(f: float) -> int:
    """Round to the nearest 10°C, like Israeli oven dials."""
    return int(round((f - 32) * 5 / 9 / 10) * 10)


def _convert_qty(m: re.Match[str]) -> str:
    qty, unit = _num(m.group(1)), m.group(2).lower()
    if unit in _UNIT_G:
        return f"{_fmt(qty * _UNIT_G[unit])} גרם"
    ml = qty * _UNIT_ML[unit]
    heb = _HEB_UNIT.get(unit.rstrip("s").replace("tbsp", "tablespoon").replace("tsp", "teaspoon"))
    return f'{m.group(0)} ({_fmt(ml)} מ"ל{", " + heb if heb else ""})'


class LocalizedRecipe(BaseModel):
    ingredients: list[str]
    instructions: list[str]
    substitutions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def localize_line(line: str, subs: dict[str, str]) -> str:
    out = _QTY_UNIT.sub(_convert_qty, line)
    out = _FAHRENHEIT.sub(lambda m: f"{f_to_c(int(m.group(1)))}°C", out)
    out = _INCH.sub(lambda m: f'{_fmt(_num(m.group(1)) * 2.54)} ס"מ', out)
    low = out.lower()
    for en, (he, note) in SUBSTITUTIONS.items():
        if en in low:
            subs[en] = f"{en} → {he}" + (f" ({note})" if note else "")
    return out


def localize(ingredients: list[str], instructions: list[str]) -> LocalizedRecipe:
    subs: dict[str, str] = {}
    ing = [localize_line(i, subs) for i in ingredients]
    ins = [localize_line(i, subs) for i in instructions]
    notes = []
    if any("cup" in i.lower() for i in ingredients):
        notes.append("כוס אמריקאית = 240 מ\"ל. כוס קמח ≈ 140 ג', כוס סוכר ≈ 200 ג'.")
    return LocalizedRecipe(ingredients=ing, instructions=ins, substitutions=list(subs.values()), notes=notes)
