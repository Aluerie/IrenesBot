# 🐬 IreBot

Irene's multipurpose Twitch bot (`@IrenesBot`), built on TwitchIO. Code is in `src/`, docs (Sphinx) in `docs/`.
It installs `Shared-Bot-Utilities` from the sibling folder `../Shared-Bot-Utilities` (the `shared` package).

## 🛠️ Commands

- `make check` runs ruff and ty, `make tests` runs pytest, `make ci` runs all three. Run `make ci` before committing.
- `make docs` builds the docs, `make chat-emotes` refreshes the emotes that the docs' chat examples draw.
- `make help` lists the rest (running the bot, VPS status and logs).

## 🚀 Deploy

A push to `main` deploys (`.github/workflows/deploy.yml`): `make ci`'s checks, then an arm64 image to
`ghcr.io/aluerie/irebot`, then `docker compose up` on the VPS. A broken commit never deploys,
but a passing one goes live right away. CI clones `Shared-Bot-Utilities` from GitHub's `main`,
so push a change there before the bot change that needs it (`make commit` does both, in that order).
Dota2Bot's API models live in `shared.apis.dota2bot`: a change there touches both bots.

## 📐 Conventions

- Commits use [gitmoji](https://gitmoji.dev/): a Unicode emoji, then a short imperative summary,
  e.g. `✨ Add !played`, `🐛 Fix the weather for cities with spaces`.
- Logging is loguru with `{}` placeholders, not `%s`. Exceptions and their policy live in `shared.errors`.
- Silence a ruff rule by name, not by code: `# ruff: ignore[blind-except]`, not `# noqa: BLE001`.
- Say "dev" (the dev machine) and "prod" (the VPS, `BOT_ENV=prod`). Don't write "at home".

## 💬 Chat messages

- Links the bot posts go without `https://` and `www.`: Twitch chat makes `speedrun.com/...` clickable on
  its own, and the prefixes waste the 500-character limit. Pass every link through `utils.web.chat_link()`
  before sending it (URLs from APIs and `bot.domain` have the prefixes), and write it the same way in docs examples.
- Command docstring summaries start with an emoji and an imperative verb ("Show ..." for answers, the action itself
  for changes), and name people as chat does ("you", "the streamer"), not "broadcaster" or "user".
- A command's chat example lives in the `Examples` section of its docstring, as a `.. twitch-chat::` block.
  Cast, badges and line wrapping are in [docs/_notes.md](docs/_notes.md).
- Emotes in examples come from Irene's channel, the ones in `docs/_extensions/chat_emotes.json`,
  so they render as images. A made-up emote name shows as plain text.
- Examples of answers from web APIs (speedrun.com, Wikipedia, weather...) use real output: run the bot's own code
  to get it instead of making it up.
