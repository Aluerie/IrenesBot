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


📚 Dota 2 Commands table
########################

The command list is pretty much a homage to :iconify:`logos:twitch` `@9kmmrbot <https://twitch.tv/9kmmrbot>`_.
The commands below work exactly in the same fashion as :iconify:`logos:twitch` `@9kmmrbot <https://twitch.tv/9kmmrbot>`_ worked long ago.

.. list-table::
    :widths: 4, 4, 14, 26
    :header-rows: 1

    * - Command Name
      - Chat Aliases
      - Description
      - Example
    * - .. _command-game-medals:

        Game Medals
      - !gm
      - Show rank medal for each player in the match.
        While you appear online in Steam, it starts with the match's average MMR.
      - .. twitch-chat::

           Irene_Adler__: !gm
           IrenesBot: [Spectating] Zeus Immortal • Morphling Immortal #2096 • Tusk Divine • Pangolier Ancient • QueenOfPain Legend • Tidehunter Archon • Earthshaker Crusader • ChaosKnight Guardian • Clockwerk Herald • Io Immortal #1
    * - .. _command-smurfs:

        Lifetime Games
      - !smurfs !lifetime
      - Show total games played for each player in the match.
      - .. twitch-chat::

           Irene_Adler__: !smurfs
           IrenesBot: Lifetime Games: Largo 9546 • Morphling 6580 • Zeus 9526 • Lina 5094 • Broodmother 5423 • Timbersaw 2455 • Warlock 6712 • EarthSpirit 926 • TemplarAssassin 994 • MonkeyKing 6056
    * - .. _command-stats:

        Live Match Player Stats
      - !stats !items !kda
      - Fetch live stats and items for a player in the current match (2 minutes delay), the streamer's by default.
        Add a hero name, hero alias, player slot or player color for somebody else,
        e.g. "!stats pa", "!stats blue", "!stats mireska", "!stats Templar Assassin".
      - .. twitch-chat::

           Irene_Adler__: !stats ta
           IrenesBot: [Spectating] [2m delay] CHLOE • TemplarAssassin lvl 12 • NW 6.8k (gold 0.4k) • KDA 0/3/3 • CS 104/12 • Mithril Hammer, Magic Wand, Power Treads, Orb of Blight, Falcon Blade
    * - .. _command-lead:

        Lead
      - !lead
      - Show which team has a gold lead and by how much, and what the lead was 5 minutes earlier.
      - .. twitch-chat::

           Irene_Adler__: !lead
           IrenesBot: [Spectating] [2m delay] Radiant 24 - Dire 17: Radiant is leading by 8.1k (5 min ago: Dire +1.2k)
    * - .. _command-gpm:

        Gold per Minute
      - !gpm
      - Show a player's gold per minute (2 minutes delay), the streamer's by default.
        Add a hero name, alias, player slot or color for somebody else, e.g. "!gpm pa".

        It's counted from the net worth, so it's a bit lower than the GPM on the end screen:
        gold spent on consumables and lost on deaths doesn't show in the net worth.
      - .. twitch-chat::

           Irene_Adler__: !gpm ta
           IrenesBot: [Spectating] [2m delay] TemplarAssassin ~612 GPM (net worth 12.3k at 20:07)
    * - .. _command-profile:

        Player Stats Profiles
      - !profile !player
      - Show link to stats profile for a player, the streamer's by default.
        Similarly to above, add a hero name, alias, player slot or color for somebody else, e.g. "!profile pa".
      - .. twitch-chat::

           Irene_Adler__: !profile ta
           IrenesBot: [Spectating] TemplarAssassin stratz.com/players/113609656
    * - .. _command-notable:

        Notable players
      - !notable !np
      - Show notable players in the match.
        This includes streamers, twitch chatters and pro-players.
        Honestly, everybody is welcome to be added as a notable player.
      - .. twitch-chat::

           Irene_Adler__: !np
           IrenesBot: AbyssalAurora as AncientApparition • Xas as Ringmaster • Maez as Spectre
    * - .. _command-server-steam-id:

        Server Steam ID
      - !server_steam_id
      - Show the server Steam ID for the current match.
      - .. twitch-chat::

           Irene_Adler__: !server_steam_id
           IrenesBot: 90295464167395331
    * - .. _command-ranked:

        Ranked
      - !ranked
      - Show whether the current match is ranked or not.
      - .. twitch-chat::

           Irene_Adler__: !ranked
           IrenesBot: Yes, it's Ranked (All Draft)
    * - .. _command-match-id:

        Match ID
      - !match_id !matchid
      - Show match id for the current game.
      - .. twitch-chat::

           Irene_Adler__: !matchid
           IrenesBot: 8123456789
    * - .. _command-played:

        Played with in Last Game
      - !played !last_game !lg !lm !lgs
      - Show recurring players from the last game present in the current game.
        Only for the matches you play, not the ones you spectate.
      - .. twitch-chat::

           Irene_Adler__: !played
           IrenesBot: Pugna played as CrystalMaiden last game • Lycan played as QueenOfPain 3 matches ago
    * - .. _command-previous-match:

        Previous Match Results
      - !pm !previous_match
      - Show a short summary for the previous match results.
        Add a number to go further back, e.g. "!pm 1" for the match before the last one.
      - .. twitch-chat::

           Irene_Adler__: !pm
           IrenesBot: Previous Match - Ranked: Win as DrowRanger 21/5/21 • ended 1d14h ago • stratz.com/matches/8648472385
    * - .. _command-score:

        Win Loss Ratio
      - !wl !score !winloss
      - Show streamer's win-loss score ratio during the live-stream.
      - .. twitch-chat::

           Irene_Adler__: !wl
           IrenesBot: Irene_Adler__: Turbo 3 W - 2 L • Unranked 1 W - 1 L
    * - .. _command-score-offline:

        Offline Win Loss Ratio
      - !wl offline
      - Show win-loss ratio for the last streamer's gaming session but also include offline games.
      - .. twitch-chat::

           Irene_Adler__: !wl offline
           IrenesBot: [Offline, 2h ago] Irene_Adler__: Ranked 4 W - 1 L • Turbo 3 W - 2 L
    * - .. _command-today:

        Heroes Played Today
      - !today
      - Show the heroes the streamer has played during the stream, with the score on each.
        While offline, it shows the last gaming session, like "!wl offline".
      - .. twitch-chat::

           Irene_Adler__: !today
           IrenesBot: Pudge 2 W - 1 L • Lina 1 W - 0 L • Invoker 0 W - 0 L, Pending: 1
    * - .. _command-mmr:

        MMR
      - !mmr !rank !medal
      - Show streamer's rank medal on their current account.
      - .. twitch-chat::

           Irene_Adler__: !mmr
           IrenesBot: Ancient 3
    * - .. _command-dotabuff:

        Stats Profile
      - !dotabuff !stratz !opendota
      - Show link to the streamer's stats profile page.
      - .. twitch-chat::

           Irene_Adler__: !dotabuff
           IrenesBot: dotabuff.com/players/123456789
    * - .. _command-status:

        Last Seen
      - !lastseen !status
      - Show which account the bot has spotted you in a match on last.
        The bot considers that account as "active" for the purposes of the commands above.
      - .. twitch-chat::

           Irene_Adler__: !lastseen
           IrenesBot: Xasthur id=198649370 status=Offline/Invisible - last seen in a match 33m40s ago
    * - .. _command-d2pt:

        D2PT Hero Builds
      - !d2pt
      - Show Dota 2 ProTracker page for the hero you're playing.
        It knows your hero once it comes through the 2 minutes of spectator delay.
      - .. twitch-chat::

           Irene_Adler__: !d2pt
           IrenesBot: dota2protracker.com/hero/Templar%20Assassin
    * - .. _command-party:

        Party Members
      - !party
      - Show known members from the current party.
        Only while you appear online in Steam.
      - .. twitch-chat::

           Irene_Adler__: !party
           IrenesBot: Irene • Xasthurize (Xas) • Tina

🖖 Tip for merging 7tv emote sets
#################################

To make bot responses look like in the "Example" column you can add those emotes quickly to your channel by merging your main 7tv emote set with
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
