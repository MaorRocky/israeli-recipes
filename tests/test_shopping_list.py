"""Tests for shabbat-holiday-meal-planner/scripts/shopping_list.py (stdlib unittest)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "shabbat-holiday-meal-planner" / "scripts" / "shopping_list.py"
sys.path.insert(0, str(SCRIPT.parent))

import shopping_list as sl  # noqa: E402


def dish(name, serves, *ings, course="main"):
    return {"name": name, "serves": serves, "course": course,
            "ingredients": [dict(zip(("item", "qty", "unit"), i)) for i in ings]}


SHABBAT = {
    "title": "ארוחת שבת",
    "kashrut": "meat",
    "guests": {"adults": 8, "kids": 4},
    "pantry": ["מלח", "שמן זית"],
    "dishes": [
        dish("עוף בתנור", 5, ("כרעיים עוף", 2, 'ק"ג'), ("שום", 6, "שיני"), ("שמן זית", 3, "כפות"), ("מלח", None, "")),
        dish("אורז לבן", 6, ("אורז", 2, "כוסות"), ("שמן זית", 1, "כף")),
        dish("סלט קצוץ", 10, ("עגבניות", 6, ""), ("מלפפונים", 6, ""), ("פטרוזיליה", 1, "צרור"), ("שום", 1, "ראש")),
        dish("עוגת תפוזים", 12, ("ביצים", 4, ""), ("סוכר", 200, "גרם"), ("שמן", 1, "כוס"), course="dessert"),
    ],
}


def find(res, name):
    for sec, items in res.sections.items():
        for e in items:
            if e["item"] == name:
                return sec, e
    return None, None


class Scaling(unittest.TestCase):
    def test_servings_count_kids_as_half(self):
        self.assertEqual(sl.servings_needed({"adults": 8, "kids": 4}), 10)

    def test_scales_and_rounds_mass(self):
        res = sl.plan(SHABBAT)
        sec, e = find(res, "כרעיים עוף")  # 2 kg for 5 -> 4 kg for 10
        self.assertEqual(sec, "בשר ועוף")
        self.assertEqual(e["amount"], '4 ק"ג')

    def test_merges_garlic_cloves_and_heads(self):
        res = sl.plan(SHABBAT)  # 6 cloves x2 = 12, plus 1 head x1 = 10 -> 22 cloves -> 3 heads
        sec, e = find(res, "שום")
        self.assertEqual(sec, "ירקות ופירות")
        self.assertEqual(e["amount"], "3 ראשי שום (22 שיניים)")
        self.assertEqual(e["dishes"], ["עוף בתנור", "סלט קצוץ"])

    def test_rice_cups_become_grams(self):
        res = sl.plan(SHABBAT)  # rice 2 cups for 6 -> 3.33 cups for 10
        _, e = find(res, "אורז")
        self.assertEqual(e["amount"], "700 גרם")  # 800 ml of rice is about 667 g

    def test_pantry_items_set_aside(self):
        res = sl.plan(SHABBAT)
        at_home = {e["item"] for e in res.at_home}
        self.assertEqual(at_home, {"מלח", "שמן זית"})
        self.assertEqual(find(res, "מלח"), (None, None))

    def test_sections_and_order(self):
        res = sl.plan(SHABBAT)
        self.assertEqual(find(res, "פטרוזיליה")[0], "עשבי תיבול")
        self.assertEqual(find(res, "ביצים")[0], "מוצרי חלב וביצים")
        self.assertEqual(find(res, "סוכר")[0], "מזווה ויבשים")
        order = list(res.sections)
        self.assertLess(order.index("ירקות ופירות"), order.index("מזווה ויבשים"))


class Conversions(unittest.TestCase):
    def plan(self, *dishes, adults=4, pantry=()):
        return sl.plan({"kashrut": "meat", "guests": {"adults": adults}, "pantry": list(pantry), "dishes": list(dishes)})

    def test_herb_cups_become_bunches(self):
        res = self.plan(dish("טאבולה", 4, ("פטרוזיליה", 2, "כוסות"), ("נענע", 2, "כפות")))
        self.assertEqual(find(res, "פטרוזיליה")[1]["amount"], "צרור אחד")
        self.assertEqual(find(res, "פטרוזיליה")[0], "עשבי תיבול")

    def test_dried_herb_goes_to_spices(self):
        res = self.plan(dish("קציצות", 4, ("פטרוזיליה מיובשת", 1, "כפית")))
        self.assertEqual(find(res, "פטרוזיליה מיובשת")[0], "תבלינים ורטבים")

    def test_lemon_juice_becomes_lemons(self):
        res = self.plan(dish("סלט", 4, ("מיץ לימון", 5, "כפות")), dish("רוטב", 4, ("לימון", 1, "")))
        self.assertEqual(find(res, "לימון")[1]["amount"], "3 יחידות")  # 75 ml = 2 lemons, plus 1

    def test_dry_goods_cups_become_grams(self):
        res = self.plan(dish("מג'דרה", 4, ("אורז", 2, "כוסות"), ("עדשים", 1, "כוס"), ("קמח", 1, "כוס")))
        self.assertEqual(find(res, "אורז")[1]["amount"], "400 גרם")
        self.assertEqual(find(res, "עדשים")[1]["amount"], "200 גרם")
        self.assertEqual(find(res, "קמח")[1]["amount"], "150 גרם")

    def test_batches_are_not_scaled(self):
        res = self.plan(dish("עוגה", 12, ("ביצים", 4, ""), ("קרם קוקוס", 1, "פחית")) | {"batches": 1}, adults=7)
        self.assertEqual(find(res, "ביצים")[1]["amount"], "4 יחידות")
        self.assertEqual(find(res, "קרם קוקוס")[1]["amount"], "חבילה אחת")

    def test_portions_override_for_some_guests(self):
        res = self.plan(dish("מנה צמחונית", 4, ("עדשים", 400, "גרם")) | {"portions": 1}, adults=10)
        self.assertEqual(find(res, "עדשים")[1]["amount"], "100 גרם")

    def test_to_taste_merges_with_quantity(self):
        res = self.plan(dish("א", 4, ("כמון", 1, "כף")), dish("ב", 4, ("כמון", "", "")))
        lines = [e for e in res.sections["תבלינים ורטבים"] if e["item"] == "כמון"]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["amount"], "כף אחת")
        self.assertIn("וגם לפי הטעם", lines[0]["notes"])

    def test_ready_made_and_radishes_have_sections(self):
        res = self.plan(dish("סלטים", 4, ("ממרח חומוס מוכן", 1, "קופסה"), ("צנוניות", 8, "")))
        self.assertEqual(find(res, "ממרח חומוס מוכן")[0], "סלטים ומוכנים")
        self.assertEqual(find(res, "צנוניות")[0], "ירקות ופירות")

    def test_duplicate_notes_collapse(self):
        d = {"name": "x", "serves": 4, "ingredients": [{"item": "לימון", "qty": 1, "unit": "", "note": "לסחיטה"},
                                                       {"item": "לימון", "qty": 1, "unit": "", "note": "לסחיטה "}]}
        res = self.plan(d)
        self.assertEqual(find(res, "לימון")[1]["notes"], ["לסחיטה"])


class Kashrut(unittest.TestCase):
    def test_clean_meat_meal(self):
        res = sl.plan(SHABBAT)
        self.assertEqual(res.errors, [])
        self.assertEqual({d["name"]: d["kashrut"] for d in res.dishes}["עוגת תפוזים"], "פרווה")

    def test_dairy_dessert_in_meat_meal_is_error(self):
        menu = json.loads(json.dumps(SHABBAT))
        menu["dishes"].append(dish("עוגת גבינה", 10, ("גבינה לבנה 5%", 500, "גרם"), ("שמנת מתוקה", 250, 'מ"ל'), course="dessert"))
        res = sl.plan(menu)
        self.assertTrue(any("עוגת גבינה" in e for e in res.errors))

    def test_coconut_milk_is_parve(self):
        self.assertEqual(sl.classify(["400 מ\"ל חלב קוקוס", "סוכר"]), set())

    def test_meat_and_dairy_in_one_dish(self):
        menu = {"kashrut": "meat", "guests": {"adults": 2},
                "dishes": [dish("פסטה עוף ושמנת", 2, ("חזה עוף", 300, "גרם"), ("שמנת מתוקה", 250, 'מ"ל'))]}
        res = sl.plan(menu)
        self.assertTrue(any("mixes meat and dairy" in e for e in res.errors))

    def test_no_kashrut_check_when_none(self):
        menu = {"kashrut": "none", "guests": {"adults": 2},
                "dishes": [dish("פסטה עוף ושמנת", 2, ("חזה עוף", 300, "גרם"), ("שמנת מתוקה", 250, 'מ"ל'))]}
        self.assertEqual(sl.plan(menu).errors, [])

    def test_egg_white_is_not_dairy(self):
        self.assertEqual(sl.classify(["2 חלבונים"]), set())


class Pesach(unittest.TestCase):
    def test_flour_is_chametz_but_matza_meal_is_not(self):
        menu = {"kashrut": "meat", "pesach": True, "avoid_kitniyot": True, "guests": {"adults": 4},
                "dishes": [dish("קציצות", 4, ("בשר טחון", 500, "גרם"), ("קמח מצה", 3, "כפות")),
                           dish("עוגה", 8, ("קמח", 2, "כוסות")),
                           dish("אורז", 4, ("אורז", 1, "כוס"))]}
        res = sl.plan(menu)
        self.assertEqual(len(res.errors), 1)
        self.assertIn("עוגה", res.errors[0])
        self.assertTrue(any("kitniyot" in w for w in res.warnings))


class Cli(unittest.TestCase):
    def run_cli(self, menu, *args):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "menu.json"
            p.write_text(json.dumps(menu, ensure_ascii=False), encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(p), *args], capture_output=True, text=True)

    def test_markdown_output_and_exit_code(self):
        r = self.run_cli(SHABBAT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("## רשימת קניות", r.stdout)
        self.assertIn("- [ ] כרעיים עוף: 4 ק\"ג", r.stdout)

    def test_blocking_error_exit_code(self):
        menu = json.loads(json.dumps(SHABBAT))
        menu["dishes"].append(dish("פשטידת גבינות", 8, ("גבינה צהובה", 200, "גרם")))
        self.assertEqual(self.run_cli(menu).returncode, 2)

    def test_invalid_input(self):
        self.assertEqual(self.run_cli({"dishes": []}).returncode, 1)


if __name__ == "__main__":
    unittest.main()
