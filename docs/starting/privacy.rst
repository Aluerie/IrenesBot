🔒 Privacy & removing the bot
=============================

The bot is a hobby project run by one person, me (:iconify:`logos:twitch` `@Irene_Adler__ <https://www.twitch.tv/Irene_Adler__>`_).
Here is what it keeps about you, and how to get rid of it.

🗃️ What the bot stores
#######################

Only what its features need to work:

* **Streamers who authorized the bot:** your Twitch user ID and the access tokens from the invite link,
  so the bot can act in your channel with the permissions you gave it.
* **Reminders:** your Twitch user ID, the channel, the text and when to send it, until the reminder is sent or deleted.
* **Timezones:** the timezone you saved with ``!timezone``, until you use ``!timezone clear``.
* **"First!" reward:** how many times each chatter was first in each channel.
* **7TV features:** your attached emote set and reward settings,
  and who requested each emote added or blacklisted with channel points (their Twitch user ID).
* **Dota 2 features:** the Steam account you connected with ``!steam-invite``,
  and nicknames of notable players.

The bot doesn't store chat messages.
When a command fails, the error report I get on Discord may include the message that caused it, so I can fix the bug.

👋 Removing the bot from your channel
#####################################

1. Disconnect :iconify:`logos:twitch` ``IrenesBot`` in your Twitch `Connections settings <https://www.twitch.tv/settings/connections>`_.
   This revokes its tokens right away, so the bot can no longer act in your channel.
2. Optionally, unmod it with ``/unmod @IrenesBot``, remove it from your 7TV editors,
   and remove it from your Steam friends.
3. If you want the data above deleted too, message me and I'll wipe it.
