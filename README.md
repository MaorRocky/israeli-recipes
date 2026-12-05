# israeli-recipes skill

An agent skill that makes AI assistants answer food and cooking questions the Israeli way. They
search top Israeli food blogs on the spot (Foody, 10 דקות, mako אוכל, ynet אוכל, עוגיו…) and
answer with Israeli ingredients, metric units, °C, kashrut and the holiday calendar.

No server and no database: just instructions and reference files in [`israeli-recipes/`](israeli-recipes/).
The agent uses its own web search and fetch tools.

## Install

- **Claude Code**: copy or link the folder into your skills directory:
  `ln -s "$PWD/israeli-recipes" ~/.claude/skills/israeli-recipes`
- **Claude.ai / Claude desktop**: zip the `israeli-recipes` folder and upload it under Settings → Capabilities → Skills.
- **Gemini**: zip the `israeli-recipes` folder and upload it as a skill in the Gemini app.
- **ChatGPT**: paste `SKILL.md` (plus the references) into a custom GPT's instructions.

## License

MIT
