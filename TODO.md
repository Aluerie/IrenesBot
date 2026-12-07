# 📝 TODO

- [ ] Make the healthcheck heartbeat (`heartbeat_task` in `src/ext/dev/control.py`) also request the bot's own public ngrok URL (`Bot.domain`), and skip the ping when it doesn't answer. Right now a dropped ngrok tunnel breaks the bot's web pages (Twitch OAuth, the 7TV token page) while the healthcheck stays green, and nothing else watches ngrok.
  - Request a cheap route that the adapter always serves, and accept any HTTP answer: only a connection error or ngrok's own error page (e.g. `ERR_NGROK_3200`, tunnel offline) means the tunnel is down.
  - Only when the bot runs with the remote adapter; with the local one there's no tunnel to check.
  - It's possible that should belong to D:/CODE/LalaBot functionality because we might implement some website or maybe overlay or maybe some other project with endpoints, or maybe we will host D:/CODE/Onebros there
- [ ] Maybe rewrite utils.fuzzy to be more performant

## 📥 From Super Productivity (outdated, either finish or prune me, but it might be really outdated)

- [ ] stv_editors should be a column in users

### 🐦LATER

- [ ] Add Readme badges (<https://github.com/Dyl-M/liquipydia> has interesting coverage one)
- [ ] Write a bit better Readme
- [ ] Investigate <https://github.com/joelparkerhenderson/github-special-files-and-paths>

### 🦄LONGTERM PLANS

- [ ] IPC
  > - <https://github.com/nouman0103/winerp/blob/main/examples/discordpy_cogs_usage.py>
  > - <https://github.com/MiroslavRosenov/better-ipc>
- [ ] Docker
- [ ] GitHub Organization (?)
- [ ] Twitch Overlay
- [ ] Dashboard
- [ ] WebSocket
- [ ] Sphinx Docs [@shibuya](https://github.com/lepture/shibuya) [@sphinx-doc.org](https://www.sphinx-doc.org/en/master/tutorial/)
  > - <https://shibuya.lepture.com/>

### 7️⃣7TV features

- [ ] The commands should be `!7tv cycle status` (shows all settings) `!7tv cycle settings` (all the flags go there` and `!7tv cycle dev-info` (dev only command that shows random shiet like reward id)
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
