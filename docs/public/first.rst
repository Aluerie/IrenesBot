🥇 "First!" reward
==================

A channel points reward that only one chatter can redeem per stream: the first one to get there.
The bot keeps score of how many times each chatter was first in your channel.

* When somebody redeems it, the bot congratulates them in chat
  and renames the reward to ``@Name was 1st today!``, so everybody can see the spot is taken.
* When the stream goes offline, the bot gives the reward its title back.
* ``!firsts`` shows the top 5 chatters who were first the most times.

.. twitch-chat::

   @reward CharlotteChatter: First! (1)
   IrenesBot: @CharlotteChatter, Gratz! you've been first 12 times gg EZ
   IreneStreamer: !firsts
   IrenesBot: DankG Top5 "First!" redeemers: 🥇 CharlotteChatter: 12 times; 🥈 AliceChatter: 5 times; 🥉 ChloeChatter: 2
      times;

To set it up, use ``!setup_first_reward`` in your chat.
It creates a ``First!`` reward that costs 1 point and can be redeemed once per stream.
You can change its title, cost, colour and so on in your :iconify:`logos:twitch` `streamer dashboard
<https://dashboard.twitch.tv/viewer-rewards/channel-points/rewards>`_: the bot remembers your title and restores it after each stream.
Please keep the "once per stream" and "once per user" limits, though, or there would be several "firsts".
If the per-stream limit changes, the bot points it out in chat, and ``!fix_first_reward`` sets both limits back.

.. note::

   Like other channel points features, it only works with the reward the bot created itself, see :ref:`channel_points_reward_tips`.
   If you delete the reward, the bot notices and tells you how to recreate it.

☝️ Commands
###########

.. autochatcommand:: ext.public.first.FirstChatterChannelRewardManagement.setup_first_reward

.. autochatcommand:: ext.public.first.FirstChatterChannelRewardManagement.fix_first_reward

.. autochatcommand:: ext.public.first.FirstChatterChannelRewardManagement.firsts
