:og:description: Dota 2 commands for Twitch chat: rank medals, live match stats, notable players, win-loss score and more.

:iconify:`thesvg-color:dota-2` Dota 2 features
==============================================

⚠️ Functionality restrictions reminder
#############################################

Unfortunately, due to implementation specifics and Valve being stupid - 
currently for the :iconify:`thesvg-color:dota-2` Dota 2 features to work:

1. You need to add the bot to your steam friends (read next section to learn how)
2. While playing Dota 2, you also need to be 🟢green-online in :iconify:`thesvg-color:dota-2` Dota 2 
   (and have rich presence visible to friends in your privacy settings - so no activity hiding) 
   for the bot to be able to see your status live.


🫂 How to connect with the bot's Steam account
###############################################

1. Use ``!steam-invite <your_steam_id>`` command in your stream's channel,
   where ``<your_steam_id>`` can be either steam_id32 (so called friend_id) or steam_id64.
2. The bot will start waiting for you to send a Steam friend request.
   So add :iconify:`bi:steam` `bot's steam account <https://steamcommunity.com/id/irenesbot>`_ to friends.
   If you somehow don't manage to send a friend request within 10 minutes of using ``!steam-invite`` command then
   you will need to start over. The bot automatically rejects all other friend invites.
3. Check if the bot accepted your friend request, just in case.

.. caution::

   Valve™️ moment: the bot won't be able to see you online or your match history for about 24 hours from the moment of accepting the friend request.
   This is normal, for some reason, human accounts also suffer from this restriction.

The commands are in the table below and after it.

.. autochatcommand:: ext.public.mmrbot.MMRBot.steam_invite


📚 Dota 2 Commands table
##########################

The command list is pretty much a homage to :iconify:`logos:twitch` `@9kmmrbot <https://twitch.tv/9kmmrbot>`_. 
The commands below work exactly in the same fashion as :iconify:`logos:twitch` `@9kmmrbot <https://twitch.tv/9kmmrbot>`_ worked long ago.

.. list-table::
    :widths: 4, 4, 20, 20
    :header-rows: 1

    * - Command Name
      - Chat Aliases
      - Description
      - Showcase (`7tv emote set <https://7tv.app/emote-sets/01JS1XW1PAAKP34984FDYZVDR7>`_ on)
    * - .. _command-game-medals:

        Game Medals
      - !gm
      - Show rank medal for each player in the match.
      - .. image:: /_static/images/dota2/gm.png
    * - .. _command-smurfs:

        Lifetime Games
      - !smurfs !lifetime
      - Show total games played for each player in the match.
      - .. image:: /_static/images/dota2/lifetime.png
    * - .. _command-stats:

        Live Match Player Stats
      - !stats !items !kda
      - Fetch live stats and items for a player in the current match (2 minutes delay).
        
        Note, you need to provide an argument for the command such as hero name, hero alias, player slot or player color.
        E.g. "!stats pa", "!stats blue", "!stats mireska", "!stats Templar Assassin".
      - .. image:: /_static/images/dota2/stats.png
    * - .. _command-lead:

        Lead
      - !lead
      - Show which team has a gold lead and by how much.
      - .. image:: /_static/images/dota2/lead.png
    * - .. _command-profile:

        Player Stats Profiles
      - !profile !player
      - Show link to stats profile for a player.
        Similarly to above, you need to provide an argument for the command such as hero name, alias; player slot or color.
      - .. image:: /_static/images/dota2/player.png 
    * - .. _command-notable:

        Notable players
      - !notable !np
      - Show notable players in the match.
        This includes streamers, twitch chatters and pro-players.
        Honestly, everybody is welcome to be added as a notable player.
      - .. image:: /_static/images/dota2/notable.png
    * - .. _command-server-steam-id:

        Server Steam ID
      - !server_steam_id
      - Show the server Steam ID for the current match.
      -
    * - .. _command-ranked:

        Ranked
      - !ranked
      - Show whether the current match is ranked or not.
      - .. image:: /_static/images/dota2/ranked.png
    * - .. _command-match-id:

        Match ID
      - !match_id !matchid
      - Show match id for the current game.
      - .. image:: /_static/images/dota2/matchid.png
    * - .. _command-played:

        Played with in Last Game
      - !played !last_game !lg !lm !lgs
      - Show recurring players from the last game present in the current game.
      - .. image:: /_static/images/dota2/last-game.png
    * - .. _command-previous-match:

        Previous Match Results
      - !pm !previous_match
      - Show a short summary for the previous match results.
        Add a number to go further back, e.g. "!pm 1" for the match before the last one.
      - .. image:: /_static/images/dota2/pm.png
    * - .. _command-score:

        Win Loss Ratio
      - !wl !score !winloss
      - Show streamer's win-loss score ratio during the live-stream.
      - .. image:: /_static/images/dota2/score.png
    * - .. _command-score-offline:

        Offline Win Loss Ratio
      - !wl offline
      - Show win-loss ratio for the last streamer's gaming session but also include offline games.
      - .. image:: /_static/images/dota2/score.png
    * - .. _command-mmr:

        MMR
      - !mmr !rank !medal
      - Show streamer's rank medal on their current account.
      - .. image:: /_static/images/dota2/mmr.png
    * - .. _command-dotabuff:

        Stats Profile
      - !dotabuff !stratz !opendota
      - Show link to the streamer's stats profile page.
      - .. image:: /_static/images/dota2/dotabuff.png
    * - .. _command-status:

        Last Seen
      - !lastseen !status
      - Show which account the bot has spotted you playing Dota 2 last on.
        The bot considers that account as "active" for the purposes of the commands above.
      - .. image:: /_static/images/dota2/lastseen.png
    * - .. _command-d2pt:

        D2PT Hero Builds
      - !d2pt
      - Show Dota 2 ProTracker page for the currently selected hero.
      - .. image:: /_static/images/dota2/d2pt.png
    * - .. _command-party:

        Party Members
      - !party
      - Show known members from the current party.
      - .. image:: /_static/images/dota2/party.png

🖖 Tip for merging 7tv emote sets
#################################

To make bot responses look like in the "Showcase" column you can add those emotes quickly to your channel by merging your main 7tv emote set with 
the `Dota 2 hero icons emote set <https://7tv.app/emote-sets/01JS1XW1PAAKP34984FDYZVDR7>`_ using a tool/bot like `potat.app/help/mergeset <https://potat.app/help/mergeset>`_. 
Some short instructions for :iconify:`logos:twitch` `@PotatBotat <https://www.twitch.tv/PotatBotat>`_ specifically:

* Add :iconify:`logos:twitch` `@PotatBotat <https://www.twitch.tv/PotatBotat>`_ to your channel by visiting https://potat.app/ and following the instructions there;
* Give it 7tv editor role, allow it to ``Create Emote Sets`` in addition to default permissions;
* Use ``#mergeset <Primary set ID> 01JS1XW1PAAKP34984FDYZVDR7`` where the second argument is the ID for the Dota 2 emote set from the showcase column;
* You can find your ``<Primary set ID>`` (the first argument) by copying the last part of the URL to your own main emote set;
* :iconify:`logos:twitch` `@PotatBotat <https://www.twitch.tv/PotatBotat>`_ will create a new emote set trying to merge the provided ones; if there are more than 1000 emotes in total - some emotes from the 2nd set won't make it;
* Now you can switch between your main set and a merged version;

🌈 In future
#############

Hopefully, another implementation for these features (using :iconify:`thesvg-color:dota-2` Dota 2 Game State Integration) is coming soon™️. 
It won't have mentioned restrictions but you will have to put a ``.cfg`` file into the :iconify:`thesvg-color:dota-2` Dota 2 directory.

🙋🏻 Notable Players Management
###############################

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_add

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_help

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_remove

.. autochatcommand:: ext.public.mmrbot.MMRBot.npm_find
