# 📝 TODO

- [ ] Web pages for the Dota commands (`!np` list, `!mmr` history), like the 7TV one at `/7tv/<channel>` (`src/ext/public/seven_tv/page.py`).
- [ ] Maybe rewrite utils.fuzzy to be more performant
- [ ] For fun, very low priority: `!towers` / `!rax` from the `buildings` of GetRealtimeStats (`team`, `type`, `lane`, `tier`, `destroyed`; the first entry is an all-zero placeholder). Nobody would really use it.

## 📥 From Super Productivity (outdated, either finish or prune me, but it might be really outdated)

### 🐦LATER

- [ ] Add Readme badges (<https://github.com/Dyl-M/liquipydia> has interesting coverage one)
- [ ] Write a bit better Readme
- [ ] Investigate <https://github.com/joelparkerhenderson/github-special-files-and-paths>

### 🦄LONGTERM PLANS

- [ ] IPC
  > - <https://github.com/nouman0103/winerp/blob/main/examples/discordpy_cogs_usage.py>
  > - <https://github.com/MiroslavRosenov/better-ipc>
- [ ] GitHub Organization (?)
- [ ] Twitch Overlay
- [ ] Dashboard
- [ ] WebSocket

### 7️⃣7TV features

- [ ] `!7tv cycle dev-info`: a dev-only command that shows debug details like the reward id (`status` and `settings` already exist)
- [ ] Image Similarity for 7TV emotes

### 🍋Dota 2 Features

- [ ] Rework !lgs - currently MinimalMatch doesn't save private accounts - so we need to save all the account ids into the database myself

## 🎡 TASKS FOR ALL MY BOTS (ALUBOT IREBOT LALABOT DOTA2BOT SHARED)

- [ ] Better logging
- [ ] Double check if we can improve Exception handling (look in D:\CODe\Yoink)
- [ ] Docs: dev-docs folder maybe with some GitHub pages that explain how everything works (for 4 bots and shared utils)
- [ ] Docs: rst-docs with user facing docs (for 4 bots and shared utils)
- [ ] Review everything and file by file
- [ ] Docstrings
- [ ] Emoji double check
- [ ] Maybe write Claude.md ? Would it be useful ?
- [ ] Is DevContainer worth it?
- [ ] A little bit less load on git-actions - I'm afraid my free accounts can hit limits if we keep adding actions - maybe reduce frequency
- [ ] After being done with Todo.md in every repo, initial reviews, refactor - can we reset migrations to a new baseline again so it doesn't look messy? (this todo bullet is missing from other bots - please add it there)
