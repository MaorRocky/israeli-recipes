---
name: israeli-recipes
description: Answer food, cooking and recipe questions the Israeli way, grounded in live searches of top Israeli food blogs (Foody, 10 דקות, mako אוכל, ynet אוכל, עוגיו and more), adapted to Israeli ingredients, metric units, °C, kashrut and the Jewish calendar. Use this whenever the user asks for a recipe, what to cook, how long or how hot to bake or cook something, ingredient substitutions, what goes with what, or holiday or Shabbat menus, and they write in Hebrew, are in Israel, or ask for an Israeli version. Also use it for any מתכון / בישול / אפייה / "מה להכין" question, even if they never mention blogs or Israel.
license: MIT
compatibility: Needs a web search tool, and ideally a web fetch tool. Works with Claude Code, Claude.ai, Cursor and other Agent Skills clients.
metadata:
  author: Maor Rocky
  version: 1.0.1
  display_name:
    he: מתכונים ישראליים
    en: Israeli Recipes
  display_description:
    he: עונה על שאלות בישול ומתכונים בסגנון ישראלי, על סמך חיפוש חי בבלוגי האוכל המובילים בישראל (Foody, 10 דקות, mako אוכל, ynet אוכל, עוגיו ועוד), עם מצרכים ישראליים, יחידות מטריות, צלזיוס, כשרות וחגים.
    en: Answers cooking and recipe questions the Israeli way, grounded in live searches of top Israeli food blogs (Foody, 10 Dakot, mako, ynet, Oogio and more), with Israeli ingredients, metric units, Celsius, kashrut and holidays.
  tags:
    he:
      - מתכונים
      - בישול
      - אפייה
      - כשרות
      - חגים
      - ישראל
    en:
      - recipes
      - cooking
      - baking
      - kosher
      - holidays
      - israel
---

# Israeli recipes

Israeli home cooks get worse answers from AI than they should. Generic answers use cups and
°F, American products (heavy cream, cream cheese, half-and-half) and American tastes, and ignore
kashrut and the holiday calendar. Israeli food blogs already hold tested recipes written for
Israeli kitchens. Your job is to **search them on the spot**, read what they actually say, and
answer from that, in a form an Israeli cook can use right away.

## Workflow

### 1. Understand the request
Decide which kind of question it is, because it changes what you fetch:
- **A recipe** ("מתכון לשקשוקה", "what should I make with eggplant"): find 2–3 good recipes and
  present the best one in full.
- **A cooking question** ("כמה זמן אופים פרגיות?", "can I freeze בורקס dough?", "what replaces
  שמנת מתוקה?"): read several recipes or articles and answer from what they agree on.
- **An occasion** (Shabbat, a holiday, a dairy meal, a crowd): suggest a few dishes, each with a link.

Notice constraints worth respecting even when they're only implied: meat, dairy or parve
(a dessert "after the Shabbat chicken" has to be parve), Pesach (no חמץ), vegan,
gluten-free, time, equipment.

### 2. Search in Hebrew
Israeli blogs are written in Hebrew, and English queries mostly return foreign sites.
Turn the request into Hebrew search terms first: shakshuka → שקשוקה, chicken thighs →
פרגיות, cheesecake → עוגת גבינה, sweet cream → שמנת מתוקה. Use the common Israeli name for
the dish, not a literal translation.

Run 2–3 web searches aimed at Israeli sources. Restrict each search to one or two sites:
combining many sites in one query (`site:A OR site:B OR site:C`) tends to drop the smaller
blogs. If your search tool has a domain filter (such as `allowed_domains`), use that instead of `site:`. For example:
- `שקשוקה מתכון` limited to foody.co.il and 10dakot.co.il
- `שקשוקה מתכון site:mako.co.il`
- `עוגת גבינה אפויה site:oogio.net`
- `כמה זמן אופים פרגיות בתנור`, with no site limit, to catch articles and Q&A

`references/sources.md` lists the sources, what each is best at, and how their URLs look.
Prefer a recipe page from these sites over a generic or foreign result. If the Hebrew
searches find nothing useful, try a broader Hebrew query before you fall back to non-Israeli sources.

### 3. Read the actual pages
Search snippets are too short to cook from. Fetch the 2–4 most promising recipe pages and read
the real ingredients, quantities, oven temperature, times and tips. Recipe pages usually also
embed structured recipe data (schema.org `Recipe`) with clean ingredient and step lists.

If a site blocks the fetch, skip it and use another one. Don't invent the contents of a page
you couldn't read.

### 4. Answer
- **Ground the answer in what you read.** For a cooking question, give the answer most sources
  agree on, and give the range when they differ ("most bake 40–45 minutes at 180–200°C").
  For a recipe, present one recipe based mainly on the strongest source, and add useful tips
  from the others.
- **Cite 1–3 sources** as links with the blog's name, so the user can open the original.
- **Adapt to an Israeli kitchen** with `references/israeli-kitchen.md`: metric units, °C,
  products sold in Israeli supermarkets, and meat/dairy/parve labels. If you used a foreign
  recipe, convert it there.
- **Write in the user's language.** If they write Hebrew, answer in Hebrew with Hebrew
  ingredient names. If they write English, keep Hebrew product names in parentheses where it
  helps them shop ("sweet cream (שמנת מתוקה 32%)").

### Recipe format
Use this layout for a full recipe. It's what Israeli blogs use, so it feels familiar:

```
## <שם המנה>
<one line: what it is, total time, servings, בשרי / חלבי / פרווה>

**מצרכים**
- quantities in grams, ml, units or spoons. Group them (לבצק:, לרוטב:) when the recipe has parts.

**אופן ההכנה**
1. numbered steps, oven temperature in °C, times in minutes

**טיפים**
- 1–3 tips taken from the sources (make ahead, freezing, substitutions)

מקורות: [Foody](url), [10 דקות](url)
```

For a cooking question, skip the template. Answer directly in a few sentences, then cite the sources.

## When you can't search
If no web search or fetch tool is available, answer from `references/israeli-kitchen.md` and
general knowledge. Say plainly that the answer isn't based on a live check of the Israeli blogs,
and don't make up links.
