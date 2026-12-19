# 📝 Some notes that shouldn't go into the docs

But I don't have a good place to put them.

## 💬 Chat examples

The bot's answers in the docs (e.g. the "Example" boxes on the Dota 2 page) are drawn by the `twitch-chat` directive
from [_extensions/twitch_chat.py](_extensions/twitch_chat.py), so edit the text in the `.rst` files instead of taking screenshots.
Put them in the body of an `.. autochatcommand::` directive: they show up as the command's "Example" box.

Words that are emote names become emotes. The emotes are saved in `_extensions/chat_emotes.json`;
when the channel's emotes change, fetch them again with `make chat-emotes`.

## 🃏 Discord card

Every page has a Discord card (a Components V2 message with buttons), see [_extensions/discord_card.py](_extensions/discord_card.py).
Discord caches it, so to see a change, post the link with a new query, e.g. `https://irenesbot.readthedocs.io/?v=2`.
