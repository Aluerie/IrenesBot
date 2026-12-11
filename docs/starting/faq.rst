:og:description: Prefixes, the moderator role, troubleshooting, removing the bot and other questions about @IrenesBot.

🤩 F.A.Q.
=========

🤯 What is the bot's prefix?
############################

* The bot's command prefixes are ``!``, ``?``, ``$``.
  Which means that the bot will respond to all of these commands: ``!hi``, ``?hi``, ``$hi`` with the same response.
  Maybe in the future the bot will support custom per channel command prefixes.
* To be short, this documentation will just write one command prefix (``!``) when mentioning a command.

🤔 Should streamers give the bot the moderator role?
#####################################################

* The bot should give itself a moderator role upon joining your channel. If it doesn't for some reason - please, mod it yourself.
  As it was said in the :ref:`how_to_invite` section -
  :iconify:`logos:twitch` twitch is silly and they rate-limit small bots quite a lot,
  which is annoying to deal with and it's possible it might break some of the bot's features.
  So again, please, moderate the bot.

  .. hint::

    You can mod the bot by typing ``/mod @IrenesBot`` in your twitch channel's chat.

🦤 Do streamers need to do something beyond inviting the bot?
#############################################################

* If a feature requires you to do extra action (e.g. add the bot account to 7tv editors)
  then the corresponding page in this documentation will instruct about it.
* If I add more public features or if you ask me to add some feature - I might add more permissions to the invite link.
  In that case you will have to open the link and authorize the bot again to have access to the new features.

👋 How do I remove the bot?
###########################

* Disconnect ``IrenesBot`` in your :iconify:`logos:twitch` Twitch `Connections settings <https://www.twitch.tv/settings/connections>`_.
  This revokes its access right away, so the bot can no longer act in your channel.
* Optionally, unmod it with ``/unmod @IrenesBot``, remove it from your 7TV editors and your Steam friends.

🗃️ What does the bot store?
############################

Only what its features need: the access tokens from the invite link, reminders, saved timezones,
"First!" counters, 7TV reward settings (including who requested which emote) and the Steam account from ``!steam-invite``.
It doesn't keep chat history. If you want your data deleted, message me
(:iconify:`logos:twitch` `@Irene_Adler__ <https://www.twitch.tv/Irene_Adler__>`_).

.. _troubleshooting:

💔 Troubleshooting
##################

In most cases - just contact me (:iconify:`logos:twitch` `@Irene_Adler__ <https://www.twitch.tv/Irene_Adler__>`_) and we will solve the problem.

🔗 The invite link doesn't work
-------------------------------

* If the page doesn't load at all - I probably turned off the web-app for some reason. Contact me.
* If the page loads but it is showing some error (e.g. ``ERR_NGROK_8012``) then also contact me.
* If your browser shows something like "Secure Connection Failed", "PR_END_OF_FILE_ERROR" then
  you can try visiting the website with a different browser or with some VPN.
  Probably, your provider blocks my suspiciously looking web-app.

🔇 The bot stopped responding
-----------------------------

* If the bot stopped responding in your channel, or its channel point features stopped working,
  it has probably lost its authorization: changing your :iconify:`logos:twitch` twitch password does that,
  and so does disconnecting the bot in your `Connections settings <https://www.twitch.tv/settings/connections>`_.
  Open the :ref:`invite link <how_to_invite>` again and press "Authorize": the bot picks your channel back up right away.
* If there is any other problem with the bot - contact me.

💡 Good to know
###############

.. _channel_points_reward_tips:

🥎 Features related to channel point rewards
---------------------------------------------

* After creating a channel points reward with bot commands -
  streamers are able to edit the resulting channel points reward in their :iconify:`logos:twitch` `streamer dashboard
  <https://dashboard.twitch.tv/viewer-rewards/channel-points/rewards>`_.
* After creating a channel points reward - the bot doesn't edit its title, description, cost, etc. because it
  would possibly result in overriding streamer's manual edits (the only exception is the "First!" reward's title, see its page).
  So if you want to include information about some dynamic settings (e.g. ``<emote_limit>`` in 'Add Cycle Emote' feature) -
  you have to include it yourself into the reward's details.
* However, please, don't disable ``Require Viewer to Enter Text`` for rewards that require user input as
  the bot won't be able to get anything, obviously.
* If the bot sets a max amount of redeems per stream or cooldown for channel points redeem - then it's probably needed
  (e.g. for "First!" redeems).
* The bot is not able to attach to previously created channel point rewards that were created by other accounts
  (e.g. by broadcaster or other bots).
  It's a twitch restriction - the bots can manage only those channel point rewards that were created by the bot itself.
  This is why every such feature has ``!feature create`` command.
* If, for some reason, the channel points redemption can't be satisfied - the bot will try to refund the points to the user.
* If the bot goes down for some reason - it will still process redemptions queue as soon as it goes online.
  Hence if you see the bot not responding - you don't need to refund the points to users yourself just yet -
  the bot will try to fix everything on its own.

✏️ Command flags
----------------

* If a command supports command flags, e.g. ``!translate Bonne soirée --to en --from fr``, then if the said command accepts
  positional text - it can only be in the beginning before non-positional command flags. This is to avoid ambiguity, e.g.
  ``!translate --to en --from fr Bonne soirée`` is technically ambiguous in a vacuum.
