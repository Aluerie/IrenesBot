7️⃣ 7TV features
================

This page documents the bot's features for adding / removing / managing `7TV <https://7tv.app/>`_ emotes.

Some of these features are managed via channel points rewards, e.g. viewers can redeem to add an emote.
You can check general philosophy of how bot's channel point rewards related features work here: :ref:`channel_points_reward_tips`.


🖊️ Making the bot your 7TV editor
#################################

.. attention::

   First of all, for 7TV bot's features to work - you need to add the bot as your 7TV editor.
   So please,

   1. Go to your `7TV editors settings page <https://7tv.app/settings/editors>`_
   2. Add Editor ``@IrenesBot``
   3. Set Editor Permissions - currently, ``Emotes Sets > ✅ Manage`` permission (the default) is enough, 
      but maybe future features will require more.
   4. At the moment, the bot doesn't automatically accept 7TV editor invites. However, you can use ``!7tv editor accept`` 
      command to make the bot accept it.
   5. The commands ``!7tv editor <subcommand>`` below might be of help.

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_editor_guide

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_editor_accept

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_editor_status


📐 Linking bot 7TV features to an emote set
###########################################

7TV features are mostly performed on 7TV emote sets, links to which the bot saves in its database. 
This documentation will refer to such emote sets as "attached emote set". 
As it was mentioned above - if the streamer uses ``!7tv editor accept`` command then the bot will attach to their currently active emote set by default.

If, in the future, the streamer decides to mess around with their 7TV emote sets, e.g. make a new one or select some other emote set as their active - 
the commands here will help to reattach the bot to a proper emote set that the streamer wants the bot to manage.

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_emoteset_status

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_emoteset_attach

🚦 "Add Permanent Emote" Channel Reward
#######################################

These commands are about managing "Add Permanent Emote". The word "permanent" here doesn't mean much - 
it's only needed to differentiate this feature from "Add Cycle Emote" which is described below.

The "Add Permanent Emote" works like this. A streamer has a channel points reward that was created with the bot's help.
When a chatter redeems while specifying which emote to add - the bot adds the requested emote. That's it. 

The requested emote can be managed with ``!7tv rename/remove/replace`` commands (including the person who requested it).

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_permanent_create

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_permanent_status

🚲 "Add Cycle Emote" Channel Reward
#####################################

These commands are about managing "Add Cycle Emote".

Cycling emotes are supposed to work as follows. 
A streamer has a channel points redeem (that was set up with the bot's help).
When a chatter redeems it with the text specifying what emote to add - 
the bot adds this emote to the channel but considers it as a "cycling emote".
Eventually, when the total amount of cycling emotes becomes more than a currently set up ``emote_limit`` - 
the bot removes the oldest emote from the channel.
In other words, the bot *cycles out* the oldest emote - hence the name for the feature.

Here is a screenshot of how it works with ``emote_limit = 2``. 

1. I add "🔵Blue" emote with an ``<emote_id>`` - the bot adds it;
2. I add "🟡Yellow" emote with its ``<7tv_link>`` - the bot adds it;
3. I add "🟣Purple" emote with its ``<emote_id>`` and ``<emote_alias>="MaybeOrange"`` 
   (so the emote will be called "MaybeOrange" and not "Purple") - 
   the bot adds it, but this time the limit came into play - it also had to remove the "🔵Blue" emote.

.. image:: /_static/images/cycling-emotes.png

.. attention::

   Sometimes it takes a bot a few seconds to add / remove the requested emotes. 
   7TV sometimes slowly responds to our requests. 
   We all know how 7TV can be laggy and annoying. 
   Well, it's quite the same when developing with it.

Similarly to "Add Permanent Emote", the emotes added this way can be managed with ``!7tv rename/remove/replace`` commands 
(including the person who requested it).

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_cycle_create

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_cycle_status

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_cycle_settings
   
.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_cycle_drop

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_cycle_showemotes

🐦‍⬛ "Remove and Blacklist Emote" Channel Reward
#################################################

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_blacklist_create

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_blacklist_status

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_blacklist_settings

🤹🏻 Emote Management
#####################

``!7tv add``, ``!7tv rename``, ``!7tv remove``, ``!7tv replace`` and ``!7tv who-added`` also work without the ``7tv`` part,
e.g. ``!add`` or ``!who-added``.

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_add

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_rename

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_remove

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_replace

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_who_added

🌐 Channel Page
#####################

Chat messages are too short for long lists, so every channel that uses these features has a web page with
its cycle emotes (who added them and which one leaves next), emote stats and blacklist:
``https://parrot-thankful-trivially.ngrok-free.app/7tv/<channel>``, e.g. ``.../7tv/irene_adler__``.
``!7tv cycle status``, ``!7tv cycle show-emotes``, ``!7tv stats`` and ``!7tv unused`` link to it.

📊 Emote Stats
#####################

The bot counts how many chat messages use each emote of the attached emote set.
A message counts once per emote, however many times it repeats it.
Commands and known bots' messages don't count, and the bot doesn't remember who sent what.

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_stats

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_unused

⚙️ Settings
#####################

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_settings_allowcommonwords

🥸 7TV Editors 
###############

.. autochatcommand:: ext.public.seven_tv.SevenTVPublic.stv_editors