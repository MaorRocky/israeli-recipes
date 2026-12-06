---
name: shabbat-holiday-meal-planner
description: >-
  Plans a Shabbat or Jewish holiday meal for an Israeli household and returns a
  ready-to-shop package, a kashrut-checked menu built from recipes on top Israeli
  food blogs (Foody, 10 Dakot, mako, ynet), quantities scaled to the number of
  guests, one merged shopping list sorted by supermarket section minus what is
  already at home, and a Thursday to Friday prep timeline. Use when the user asks
  to plan a Friday night dinner, a holiday meal (Rosh Hashana, Pesach seder,
  Shavuot, Sukkot, Hanukkah) or a weekly Shabbat menu, mentions guests, what is
  in the fridge or kashrut limits, or writes "tafrit leShabbat", "ma levashel
  leShabbat", "reshimat kniyot", "תפריט לשבת", "רשימת קניות לחג". Do NOT use for a
  single recipe lookup, restaurant operations (use israeli-restaurant-ops) or
  food business licensing (use israeli-food-business-compliance).
license: MIT
compatibility: Needs web search (and ideally web fetch) to read Israeli recipe blogs. The shopping list script needs Python 3 with no extra packages and no network. Where scripts cannot run, follow the manual route in Step 5.
---

# Shabbat and Holiday Meal Planner

Hosting a Friday night dinner or a holiday meal in Israel means juggling a menu that suits
everyone, kashrut, quantities for a crowd, one trip to the supermarket and a cooking schedule
that ends before candle lighting. This skill takes what the user knows (who is coming, what
they eat, what is already at home) and returns a finished plan they can shop and cook from.

## Instructions

### Step 1: Collect the user's details
Ask only for what is missing, in one short message, and suggest defaults so the user can just say "yes":
- Occasion and date: Shabbat dinner, Shabbat lunch, or which holiday (Rosh Hashana, Pesach seder, Shavuot, Sukkot, Hanukkah, other).
- Guests: number of adults and of kids (kids count as half a portion).
- Kashrut: a meat meal, a dairy meal, or not kosher. For Pesach, ask whether they avoid kitniyot.
- Dietary limits: vegetarian or vegan guests, gluten free, nut allergies, kids who eat plain food.
- What is already at home: leftovers, vegetables in the fridge, pantry staples. Plan around them.
- Effort and time: how many hours they can cook, and whether store-bought items (challah, salads, dessert) are fine.

Default when the user gives little: Shabbat dinner, meat meal, kosher style, 6 adults, about 3 hours of cooking.

### Step 2: Build the menu skeleton
Use `references/menu-planning.md` for the structure of each occasion, the traditional dishes,
and portion sizes. A typical Shabbat dinner is challah, 3 to 5 salads, a first course (often fish
or soup), one or two mains, two sides and a dessert. Respect the constraints from Step 1:
- In a meat meal every dish, including dessert, must be meat or parve. Use parve substitutes from `references/israeli-kitchen.md`.
- Give vegetarian guests a real main, not only sides.
- Use what the user already has (fridge vegetables go into salads or sides).
- Keep the total cooking within the user's time: prefer dishes that can be made Thursday or kept warm on the plata.

If the user is in the conversation, show the skeleton as a short list and adjust it before you
search, so you do not fetch recipes for dishes they will reject. If they asked for the whole plan
in one go, state your assumptions at the top of the final answer and continue.

### Step 3: Find a recipe for every dish on Israeli blogs
For each dish, search Israeli recipe sites in Hebrew (sources and search tips are in
`references/sources.md`). Restrict each search to one or two sites, or use the search tool's
domain filter. Fetch the recipe page and copy the real ingredient list with quantities, the
number of servings, oven temperature and times. Recipe pages often embed schema.org `Recipe`
data with clean lists.

When a recipe does not say how many it serves, estimate it from the main ingredient and the
portion table in `references/menu-planning.md` (for example 8 chicken pieces serve 4 adults).
Ingredients sometimes appear only in the method (oil, eggs, water); add them.

If a site blocks the fetch, use another. Never invent a recipe's ingredients. If you cannot read
any page for a dish, say so and offer a store-bought alternative.

### Step 4: Write the menu file
Write `menu.json` in the format described in `references/menu-json.md`: guests, kashrut,
Pesach flags, pantry items, and each dish with its source URL, its "serves" number and its
ingredients (item, qty, unit). Copy quantities exactly as the recipe gives them, cups and
spoons included: the script scales them and converts herbs to bunches, lemon juice to lemons and
dry goods (rice, flour, sugar, lentils) to grams.
- Cakes, challah and other baking: set `"batches": 1` (or 2) so the script buys whole recipes instead of a fraction of one.
- A dish only some guests eat (a vegetarian main): set `"portions"` to the number who eat it.

### Step 5: Run the shopping list script and fix what it flags
Run the script from this skill's folder (or give its full path):

```
python3 scripts/shopping_list.py /path/to/menu.json --out /path/to/shopping-list.md
```

The script checks kashrut and chametz, scales every recipe to the number of guests, merges the
same ingredient across dishes, converts units and sorts the list by supermarket section.
- Exit code 2 means a blocking problem, for example a dairy dessert in a meat meal or flour on
  Pesach. Replace the dish (or the ingredient) with a fitting one, update `menu.json`, and run again
  until it exits 0.
- Read the warnings (unknown units, kitniyot, fish cooked with meat) and fix the ones that matter.

Manual route, when scripts cannot run: do the same steps by hand. Multiply each recipe by
(guests divided by serves), add up equal ingredients, convert to grams, ml or units, group by
section in the order the script uses (produce, herbs, meat and poultry, fish, dairy and eggs, bread,
pantry, spices, frozen, drinks), and check kashrut yourself with `references/israeli-kitchen.md`.

### Step 6: Build the prep timeline
Using `references/menu-planning.md`, schedule the work backwards from serving time: what to buy
and make on Thursday (doughs, desserts, salads that keep, marinades), what to cook Friday morning,
and what goes on the plata or into a warm oven before Shabbat. Tell the user to check the candle
lighting time for their city instead of guessing it.

### Step 7: Deliver the package
Give the user, in their language (Hebrew by default):
1. The menu, with a link to each recipe and a meat, dairy or parve label.
2. The shopping list exactly as the script produced it, with checkboxes, plus the "already at home" items to double-check.
3. The prep timeline.
4. Short notes: substitutions you made, scaled quantities to watch (for example, a doubled cake needs a larger pan), and store-bought shortcuts.

Offer to save everything as one file the user can print or send on WhatsApp.

## Examples

### Example 1: Friday night dinner for guests
User says: "יש לנו 8 מבוגרים ו-4 ילדים בשישי, בשרי, יש לי במקרר קישואים וגזר. תכין תפריט ורשימת קניות"
Actions:
1. Confirm defaults (dinner, about 3 hours of cooking, store-bought challah).
2. Skeleton: challah, 4 salads (one with the zucchini, one with the carrots), chicken in the oven, rice, roasted vegetables, a parve dessert.
3. Find each recipe on Foody and 10 Dakot, write `menu.json` with 8 adults and 4 kids, run the script.
Result: a 10 portion menu with links, a merged shopping list by section without the zucchini and carrots, and a Thursday to Friday timeline.

### Example 2: The script blocks a dairy dessert
The menu has a cheesecake after a meat main, and the script exits 2 with "is dairy but the meal is meat".
Actions: swap it for a parve dessert from an Israeli blog (for example an orange and almond cake), update `menu.json`, run again.
Result: the script exits 0 and the dessert is labeled parve.

### Example 3: Pesach seder
User says: "Seder for 14, we're Ashkenazi, no kitniyot, I have matza meal and potatoes"
Actions: set `"pesach": true` and `"avoid_kitniyot": true`, plan the seder plate and courses from `references/menu-planning.md`, prefer recipes marked kosher for Pesach. The script flags any flour or rice.
Result: a seder menu and shopping list with no chametz and no kitniyot, matza meal and potatoes listed as already at home.

## Bundled Resources

### Scripts
- `scripts/shopping_list.py`: reads `menu.json`, checks kashrut and chametz, scales to the number of guests, merges ingredients, converts units and writes a sectioned Markdown shopping list. Python 3 standard library only, no network. Run: `python3 scripts/shopping_list.py menu.json --out shopping-list.md` (add `--json` for structured output).

### References
- `references/menu-planning.md`: menu structure per occasion, traditional dishes, portion sizes per adult, and prep timeline templates. Consult in Steps 2 and 6.
- `references/menu-json.md`: the exact `menu.json` format the script reads, with a full example. Consult in Step 4.
- `references/israeli-kitchen.md`: units, foreign to Israeli ingredient substitutions, kashrut rules and parve swaps, holidays and seasonal produce. Consult whenever adapting or checking a dish.
- `references/sources.md`: Israeli recipe sites, what each is best at, and search tips. Consult in Step 3.

## Gotchas
- Recipes on Israeli blogs often list "serves 4 to 6". Use the lower number for "serves" so you do not under-buy.
- Kids eat about half a portion, but teenagers eat like adults. Count teenagers as adults.
- Quantities like "a pinch" or "to taste" have no amount. Leave qty empty and the script lists them without a quantity.
- Blogs sometimes list eggs or oil only inside the method text. Read the method, not only the ingredient list.
- A doubled baking recipe needs a bigger pan or two pans and a longer bake. Say so in the notes.
- Shabbat food that stays on the plata keeps cooking. Undercook rice, pasta and vegetables slightly.

## Troubleshooting

### Error: the script exits 1
Cause: `menu.json` is not valid JSON, has no dishes, or a dish is missing "serves".
Solution: check the file against `references/menu-json.md`, fix it and run again.

### Error: the script exits 2
Cause: a blocking kashrut or Pesach problem, listed under "⛔" in the output.
Solution: replace the dish or the ingredient, then run again. Do not deliver a list with blocking errors.

### Warning: "Unknown unit"
Cause: a unit the script does not know (for example "handful").
Solution: convert it to grams, ml or units yourself in `menu.json` and run again.

## Reference Links

| Source | URL | What to Check |
|--------|-----|---------------|
| Foody | https://foody.co.il | The largest Israeli recipe database |
| 10 Dakot | https://www.10dakot.co.il | Quick everyday recipes |
| mako food | https://www.mako.co.il/food | Holiday and chef recipes |
| ynet food | https://www.ynet.co.il/food | Holiday menus and chef recipes |
| Oogio | https://oogio.net | Baking and desserts |
| Kipa food | https://www.kipa.co.il/אוכל/ | Kosher, Shabbat and holiday cooking |
