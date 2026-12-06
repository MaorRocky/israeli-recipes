# Shabbat and Holiday Meal Planner (agent skill)

An agent skill that plans a Shabbat or Jewish holiday meal for an Israeli household and hands back a
ready-to-shop package:

- a **menu** built from real recipes on top Israeli food blogs (Foody, 10 דקות, mako, ynet, עוגיו, כיפה),
  checked for kashrut (meat, dairy, parve) and, on Pesach, for chametz and kitniyot;
- **quantities scaled** to the number of guests (kids count as half a portion);
- **one merged shopping list**, sorted by supermarket section, without what is already at home;
- a **prep timeline** from Thursday to Friday afternoon.

The user brings who is coming, what they eat, what is in the fridge and how much time they have.
The agent searches the blogs, writes `menu.json`, and runs
[`scripts/shopping_list.py`](shabbat-holiday-meal-planner/scripts/shopping_list.py), which does the
checks and the math deterministically (Python standard library, no network).

The skill lives in [`shabbat-holiday-meal-planner/`](shabbat-holiday-meal-planner/), with a full Hebrew
version in `SKILL_HE.md`.

## Install

- **Claude Code**: `ln -s "$PWD/shabbat-holiday-meal-planner" ~/.claude/skills/shabbat-holiday-meal-planner`
- **Claude.ai / Claude Desktop / Gemini**: zip the `shabbat-holiday-meal-planner` folder and upload it as a skill.
- **ChatGPT**: put `SKILL.md` and the `references/` files in a custom GPT's instructions and knowledge, and enable code interpreter for the script.

## Development

```bash
python3 -m unittest discover -s tests
python3 shabbat-holiday-meal-planner/scripts/shopping_list.py path/to/menu.json
```

Releases are tagged `v*`. The release workflow signs `SKILL.md`, `SKILL_HE.md` and `metadata.json`
with a Sigstore attestation.

## License

MIT
