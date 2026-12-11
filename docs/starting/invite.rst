:og:description: Add @IrenesBot to your Twitch channel: the invite link and what permissions it asks for.

.. _how_to_invite:

:iconify:`logos:twitch` How to invite the bot
=============================================

💌 Invite Link
##############

Use this link:

.. highlights::

    .. oauth-link:: public

Yes, I'm sorry - I know the link looks ugly and the host ``parrot-thankful-trivially.ngrok-free.app`` looks suspicious as hell.
:iconify:`logos:twitch` Twitch needs a running web-app with a public URL to send you back to after you authorize the bot,
and a fancy looking domain costs money, while this one is free (see how it says "free").
I assure you, it's safe to click. A few other people and I have already authorized the bot this way.

The link redirects you to a normal :iconify:`logos:twitch` twitch.tv authorization page, like in the screenshot below.
There, you can read what permissions my bot is asking from you and press "Authorize" if you are okay with giving my bot those permissions.

.. image:: /_static/images/authorize.png
    :align: center
    :width: 400

.. caution::

    The link asks for "Grant or remove the moderator role from users in your channel" permission only in order to moderate itself.
    It won't remove/add anybody else.
    Sadly, the bot itself needs the moderator role because :iconify:`logos:twitch` twitch is stupid (common theme, huh) and they rate-limit
    small bot accounts with

    * ``Your message was not sent because you are sending messages too quickly``
    * ``Your message was not sent because it is identical to the previous one you sent, less than 30 seconds ago``

    even when the bot is not trying to be a bad actor.

🚀 What's next
##############

Thanks for adding the bot!

* Type ``!help`` in your chat to check that the bot is there.
* Have a look at :doc:`all the commands <commands>`. Some features need a bit of setup,
  e.g. 7TV ones need the bot as your 7TV editor: their pages explain how.
* If the link doesn't work or the bot doesn't respond, see :ref:`troubleshooting`.
