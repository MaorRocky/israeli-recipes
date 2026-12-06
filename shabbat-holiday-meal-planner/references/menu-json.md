# menu.json format

`scripts/shopping_list.py` reads this file. Write it in Step 4.

## Fields

| Field | Required | Meaning |
|---|---|---|
| `title` | no | Heading for the shopping list, for example "ארוחת שבת, 12.12" |
| `kashrut` | yes | `meat`, `dairy`, `parve` or `none` (not kosher, skips the meat and dairy check) |
| `pesach` | no | `true` to flag chametz (flour, bread, pasta, yeast and so on). Matza meal is allowed |
| `avoid_kitniyot` | no | `true` to also warn about rice, legumes, corn, sesame |
| `guests.adults` | yes* | Number of adults (count teenagers as adults) |
| `guests.kids` | no | Number of kids |
| `guests.kid_portion` | no | Portion size of a kid, default `0.5` |
| `pantry` | no | Items already at home, as strings. "מלח" also covers "מלח גס", but "שמן זית" does not cover plain "שמן" |
| `dishes` | yes | List of dishes, see below |

*At least one adult or kid.

### Each dish

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Dish name, in the user's language |
| `course` | no | `challah`, `salad`, `first`, `main`, `side`, `dessert` |
| `source` | no | URL of the recipe page |
| `serves` | yes | How many portions the recipe as written makes (use the lower number of a range) |
| `ingredients` | yes | List of `{ "item", "qty", "unit", "note" }` |
| `batches` | no | Buy this many whole recipes instead of scaling to the guests. Use for cakes, challah and other baking |
| `portions` | no | Scale to this many portions instead of all guests, for a dish only some guests eat (a vegetarian main) |

- `item`: the ingredient as you would look for it in the store ("כרעיים עוף", not "עוף"). Use the same name for the same ingredient across dishes so they merge.
- `qty`: a number, a fraction string ("1/2", "1 1/2"), or empty for "to taste".
- `unit`: grams (גרם, ק"ג), volume (מ"ל, ליטר, כוס, כף, כפית), count (empty, יחידות, ראש), garlic (שיני / שן, or ראש for a head), bunch (צרור), pack (חבילה, פחית, קופסה). English units (g, kg, cup, tbsp, tsp, oz, lb) also work.
- `note`: optional, shown next to the item ("קלופים", "כשר לפסח").

Conversions the script makes for you: fresh herbs in cups or spoons become bunches (about 2 cups
of leaves each), lemon juice becomes whole lemons (about 3 tablespoons each), and dry goods in cups
(flour, sugar, rice, lentils, bulgur, couscous, oats, cocoa, nuts, breadcrumbs) become grams.
A "to taste" line merges into a quantified line of the same item.

## Example

```json
{
  "title": "ארוחת שבת",
  "kashrut": "meat",
  "guests": {"adults": 8, "kids": 4},
  "pantry": ["מלח", "פלפל שחור", "שמן זית", "קישואים", "גזר"],
  "dishes": [
    {
      "name": "עוף בתנור עם תפוחי אדמה",
      "course": "main",
      "source": "https://www.10dakot.co.il/recipe/...",
      "serves": 5,
      "ingredients": [
        {"item": "כרעיים עוף", "qty": 2, "unit": "ק\"ג"},
        {"item": "תפוחי אדמה", "qty": 1, "unit": "ק\"ג"},
        {"item": "שום", "qty": 6, "unit": "שיני"},
        {"item": "שמן זית", "qty": 3, "unit": "כפות"},
        {"item": "פפריקה מתוקה", "qty": 1, "unit": "כף"},
        {"item": "מלח", "qty": "", "unit": ""}
      ]
    },
    {
      "name": "סלט קישואים וגזר",
      "course": "salad",
      "source": "https://foody.co.il/foody_recipe/...",
      "serves": 6,
      "ingredients": [
        {"item": "קישואים", "qty": 4, "unit": ""},
        {"item": "גזר", "qty": 3, "unit": ""},
        {"item": "לימון", "qty": 1, "unit": ""},
        {"item": "נענע", "qty": 1, "unit": "צרור"}
      ]
    },
    {
      "name": "עוגת שוקולד פרווה",
      "course": "dessert",
      "source": "https://www.oogio.net/...",
      "serves": 12,
      "batches": 1,
      "ingredients": [
        {"item": "קמח", "qty": 1.5, "unit": "כוסות"},
        {"item": "סוכר", "qty": 1, "unit": "כוס"},
        {"item": "קקאו", "qty": 0.5, "unit": "כוס"},
        {"item": "ביצים", "qty": 3, "unit": ""},
        {"item": "שמן", "qty": 0.75, "unit": "כוס"}
      ]
    }
  ]
}
```

Run: `python3 scripts/shopping_list.py menu.json --out shopping-list.md`
