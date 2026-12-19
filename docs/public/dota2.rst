:og:description: Dota 2 commands for Twitch chat: rank medals, live match stats, notable players, win-loss score and more.

:iconify:`thesvg-color:dota-2` Dota 2 features
==============================================

📋 Requirements
###############

For the :iconify:`thesvg-color:dota-2` Dota 2 features to work, you need to add the bot to your Steam friends
(read next section to learn how). That's it: you can appear Invisible or Offline in Steam, the bot still finds your match.

A few things to know:

* The bot checks for your match every 30 seconds, and the match data comes with the usual 2 minutes of spectator delay.
  So the players show up a minute or two after you accept the match, and their heroes about 2 minutes after the draft.
* Until the heroes show up, chatters can pick players by slot number or color, e.g. ``!stats 3`` or ``!stats blue``.
  Hero names like ``!stats pa`` work once the heroes are there.
* The live match commands work for the matches you play and the ones you spectate (they get a ``[Spectating]`` tag).
  Replays aren't live matches, so the bot doesn't see them.
* For the first few hours after you add the bot, Valve hides you from it,
  so during that time it finds your match only while you appear online in Steam.
* Appearing online in Steam still has a few perks, because then the bot sees your Rich Presence:
  it notices your match the moment it starts, ``!gm`` shows the match's average MMR,
  and ``!party`` works (Steam doesn't show the party of people who appear offline).


🫂 How to connect with the bot's Steam account
##############################################

1. Use ``!steam-invite <your_steam_id>`` command in your stream's channel,
   where ``<your_steam_id>`` can be either steam_id32 (so called friend_id) or steam_id64.
2. Add :iconify:`bi:steam` `bot's steam account <https://steamcommunity.com/id/irenesbot>`_ to friends.
   The order doesn't matter: send the friend request before or within an hour after ``!steam-invite``.
   The bot accepts it only from the account you named, so nobody else can link their account to your channel.
   If you don't make it within the hour, just use ``!steam-invite`` again.
3. The bot replies in chat once it has accepted the request.

Already Steam friends with the bot, e.g. to link the account to another channel?
Use ``!steam-invite`` and then send the bot any Steam chat message from that account within an hour.

.. caution::

   Valve™️ moment: Valve hides a new friend's match history for a few hours after the friend request is accepted,
   so ``!pm`` won't work right away. This is normal, for some reason, human accounts also suffer from this restriction.
   If the live match commands don't pick up your match at first either, give it the same few hours.

The commands are in the table below and after it.

.. autochatcommand:: ext.public.mmrbot.MMRBot.steam_invite


📚 Dota 2 Commands
##################

The command list is pretty much a homage to :iconify:`logos:twitch` `@9kmmrbot <https://twitch.tv/9kmmrbot>`_.
The commands below work exactly in the same fashion as :iconify:`logos:twitch` `@9kmmrbot <https://twitch.tv/9kmmrbot>`_ worked long ago.

.. command-table:: ext.public.mmrbot

🔴 Live match
#############

.. autochatcommand:: ext.public.mmrbot.MMRBot.game_medals

.. autochatcommand:: ext.public.mmrbot.MMRBot.smurfs

.. autochatcommand:: ext.public.mmrbot.MMRBot.stats

.. autochatcommand:: ext.public.mmrbot.MMRBot.lead

.. autochatcommand:: ext.public.mmrbot.MMRBot.gpm

.. autochatcommand:: ext.public.mmrbot.MMRBot.profile

.. autochatcommand:: ext.public.mmrbot.MMRBot.notable_players

.. autochatcommand:: ext.public.mmrbot.MMRBot.ranked

.. autochatcommand:: ext.public.mmrbot.MMRBot.match_id

.. autochatcommand:: ext.public.mmrbot.MMRBot.server_steam_id

.. autochatcommand:: ext.public.mmrbot.MMRBot.dota2protracker_hero_page

📜 Match history
################

.. autochatcommand:: ext.public.mmrbot.MMRBot.played_with

.. autochatcommand:: ext.public.mmrbot.MMRBot.previous_match

.. autochatcommand:: ext.public.mmrbot.MMRBot.score

.. autochatcommand:: ext.public.mmrbot.MMRBot.offline

.. autochatcommand:: ext.public.mmrbot.MMRBot.today

👤 Streamer's account
#####################

.. autochatcommand:: ext.public.mmrbot.MMRBot.mmr

.. autochatcommand:: ext.public.mmrbot.MMRBot.dotabuff

.. autochatcommand:: ext.public.mmrbot.MMRBot.status

.. autochatcommand:: ext.public.mmrbot.MMRBot.party

🖖 Tip for merging 7tv emote sets
#################################

To make bot responses look like in the "Example" boxes you can add those emotes quickly to your channel by merging your main 7tv emote set with
the `Dota 2 hero icons emote set <https://7tv.app/emote-sets/01JS1XW1PAAKP34984FDYZVDR7>`_ using a tool/bot like `potat.app/help/mergeset <https://potat.app/help/mergeset>`_.
Some short instructions for :iconify:`logos:twitch` `@PotatBotat <https://www.twitch.tv/PotatBotat>`_ specifically:

* Add :iconify:`logos:twitch` `@PotatBotat <https://www.twitch.tv/PotatBotat>`_ to your channel by visiting https://potat.app/ and following the instructions there;
* Give it 7tv editor role, allow it to ``Create Emote Sets`` in addition to default permissions;
* Use ``#mergeset <Primary set ID> 01JS1XW1PAAKP34984FDYZVDR7`` where the second argument is the ID for the Dota 2 emote set from the showcase column;
* You can find your ``<Primary set ID>`` (the first argument) by copying the last part of the URL to your own main emote set;
* :iconify:`logos:twitch` `@PotatBotat <https://www.twitch.tv/PotatBotat>`_ will create a new emote set trying to merge the provided ones; if there are more than 1000 emotes in total - some emotes from the 2nd set won't make it;
* Now you can switch between your main set and a merged version;

🙋🏻 Notable Players Management
###############################

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_add

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_help

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_remove

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_find
