# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Fun commands for my channel: love meter, magic ball, roulette and such."""

from __future__ import annotations

import asyncio
import random
from typing import TYPE_CHECKING

from twitchio.ext import commands

from core import PersonalComponent
from shared import globs
from utils import const

if TYPE_CHECKING:
    from core import Bot, Context


__all__ = ("ChannelFun",)


class ChannelFun(PersonalComponent):
    """Fun commands for my channel: love meter, magic ball, roulette and such.

    Notes
    -----
    * Commands in this file are sorted alphabetically.
    """

    @commands.cooldown(rate=1, per=60, key=commands.BucketType.channel)
    @commands.command()
    async def boink(self, ctx: Context) -> None:
        """📣 Announce that it's time for the obligatory boink.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !boink
           @announcement IrenesBot: it's time to boink Boink
        """
        await ctx.send_announcement(content=f"it's time to boink {const.Stv.Boink}", color="purple")

    @commands.command(aliases=["lorem", "ipsum"])
    async def loremipsum(self, ctx: Context) -> None:
        """📜 Send a chat message's worth of lorem ipsum.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !lorem
           IrenesBot: Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer nec odio. Praesent libero. Sed
              cursus ante dapibus diam. Sed nisi. Nulla quis sem at nibh elementum imperdiet. Duis sagittis ipsum.
              Praesent mauris. Fusce nec tellus sed augue semper porta. Mauris massa. Vestibulum lacinia arcu eget
              nulla. Class aptent taciti sociosqu ad litora torquent per conubia nostra, per inceptos himenaeos.
              Curabitur sodales ligula in libero. Sed dignissim lacinia nunc. Curabitur tortor. Pellentesque nibh.
        """
        await ctx.send(  # cSpell:disable
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer nec odio. Praesent libero. "
            "Sed cursus ante dapibus diam. Sed nisi. Nulla quis sem at nibh elementum imperdiet. "
            "Duis sagittis ipsum. Praesent mauris. Fusce nec tellus sed augue semper porta. Mauris massa. "
            "Vestibulum lacinia arcu eget nulla. Class aptent taciti sociosqu ad litora torquent per conubia nostra, "
            "per inceptos himenaeos. Curabitur sodales ligula in libero. Sed dignissim lacinia nunc. Curabitur tortor. "
            "Pellentesque nibh."
        )  # cSpell:enable

    @commands.command()
    async def love(self, ctx: Context, *, arg: str) -> None:
        """💘 Measure the love between you and a chatter, or anything else.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !love @AliceChatter
           IrenesBot: 73% love between @CharlotteChatter and @AliceChatter widepeepoHappyRightHeart
           AliceChatter: !love @Irene_Adler__
           IrenesBot: The @AliceChatter's love for our beloved Irene transcends all
        """

        def choose_love_emote() -> tuple[int, str]:
            love = random.randint(0, 100)
            if love < 10:
                emote = const.Stv.donkSad
            elif love < 33:
                emote = const.Ffz.sadKEK
            elif love < 66:
                emote = const.Stv.donkHappy
            elif love < 88:
                emote = const.Stv.widepeepoHappyRightHeart
            else:
                emote = const.Stv.DankL
            return love, emote

        # chr(917504) is a weird "unknown" invisible symbol 7tv appends to the message
        # and the rest is just to get a possible clear name in case chatter was mentioning one
        potential_name = arg.replace(chr(917504), "").strip().removeprefix("@").lower()
        if potential_name in const.BotsLowerName:
            await ctx.send("Silly organic, bots cannot know love BibleThump")
        elif potential_name == ctx.chatter.name:
            await ctx.send("pls")
        elif potential_name == const.LowerName.Irene:
            await ctx.send(f"The {ctx.chatter.mention}'s love for our beloved Irene transcends all")
        else:
            love, emote = choose_love_emote()
            await ctx.send(f"{love}% love between {ctx.chatter.mention} and {arg} {emote}")

    @commands.command(name="decide", aliases=["ball", "8ball", "answer", "question", "yesno"])
    async def magic_ball(self, ctx: Context, *, text: str | None = None) -> None:
        """🎱 Ask the Magic Ball a yes-or-no question.

        Better than ChatGPT.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !8ball will Irene beat Isshin today?
           IrenesBot: The heavens point to yes
        """
        if text is None:
            await ctx.send(f"Wrong command usage! You need to ask the bot yes/no question with it {const.Ffz.peepoWTF}")
            return

        options = [
            "69% for sure",
            "Are you kidding?!",
            "Ask again",
            "Better not tell you now",
            "Definitely... not",
            "Don't bet on it",
            "don't count on it",
            "Doubtful",
            "For sure",
            "Forget about it",
            "Hah!",
            "Hells no.",
            "If the Twitch gods grant it",
            "Impossible!In due time",
            "Indubitably!",
            "It is certain",
            "It is so",
            "Leaning towards no",
            "Look deep in your heart and you will see the answer",
            "Most definitely",
            "Most likely",
            "My sources say yes",
            "Never",
            "No way!",
            "No.",
            "Of course!",
            "Outlook good",
            "Outlook not so good",
            "Perhaps",
            "Possibly",
            "Please.",
            "That's a tough one",
            "That's like totally a yes. Duh!",
            "The answer might not be not no",
            "The answer to that isn't pretty",
            "The heavens point to yes",
            "Who knows?",
            "Without a doubt",
            "Yesterday it would've been a yes, but today it's a yep",
            "You will have to wait",
        ]
        await ctx.send(random.choice(options))

    @commands.command()
    async def oversight(self, ctx: Context) -> None:
        """🌳 Send the famous Oversight Dark Willow copypasta.

        Examples
        --------
        .. twitch-chat::

           ChloeChatter: !oversight
           IrenesBot: The biggest🙌💯oversight🔭🔍with Dark✊🏾Willow🌳is that she's unbelievably sexy🤤💦🍆. I can't go
              on a hour🕐of my day🌞without thinking💭💦about plowing👉👌🚜that tight😳wooden🌳ass💦🍑. I'd kill🔫😱a
              man👨 in cold❄️blood😈just to spend💷a minute⏱️with her crotch🍑😫grinding against my
              throbbing💦🍆💦manhood💦🍆💦as she whispers🙊😫terribly dirty💩💩things to me in her
              geographically🌍🌎ambiguous🌏🗺️accent 🇮🇪
        """
        await ctx.send(
            "The biggest🙌💯oversight🔭🔍with Dark✊🏾Willow🌳is that she's unbelievably sexy🤤💦🍆. "
            "I can't go on a hour🕐of my day🌞without thinking💭💦about plowing👉👌🚜that tight😳wooden🌳ass💦🍑. "
            "I'd kill🔫😱a man👨 in cold❄️blood😈just to spend💷a minute⏱️with her crotch🍑😫grinding against "
            "my throbbing💦🍆💦manhood💦🍆💦as she whispers🙊😫terribly dirty💩💩things to me in her "
            "geographically🌍🌎ambiguous🌏🗺️accent 🇮🇪"
        )

    @commands.cooldown(rate=1, per=60, key=commands.BucketType.channel)
    @commands.command(aliases=["rr", "russianroulette"])  # cSpell: ignore russianroulette
    async def roulette(self, ctx: Context) -> None:
        """🔫 Play Russian roulette: lose, and you're timed out.

        Examples
        --------
        .. twitch-chat::

           CharlotteChatter: !rr
           IrenesBot: /me places the revolver to @CharlotteChatter's head monkaGIGAGUN
           IrenesBot: 3️⃣ monkaS ...
           IrenesBot: 2️⃣ monkaH ...
           IrenesBot: 1️⃣ monkaGIGA ... The trigger is pulled...
           IrenesBot: Revolver fires! @CharlotteChatter lies dead in chat Deadge
           @system CharlotteChatter has been timed out for 30 seconds.
        """
        mention = ctx.chatter.mention

        for phrase in [
            f"/me places the revolver to {mention}'s head {const.Ffz.monkaGIGAGUN}",
            f"{globs.DIGITS[3]} {const.Global.monkaS} ... ",
            f"{globs.DIGITS[2]} {const.Ffz.monkaH} ... ",
            f"{globs.DIGITS[1]} {const.Ffz.monkaGIGA} ... The trigger is pulled... ",
        ]:
            await ctx.send(phrase)
            await asyncio.sleep(0.87)

        if ctx.chatter.moderator:
            # Special case: we will not kill any moderators
            await ctx.send(f"Revolver malfunctions! {mention} is miraculously alive! {const.Stv.PogChampPepe}")
        elif random.randint(0, 1):
            await ctx.send(f"Revolver clicks! {mention} has lived to survive roulette! {const.Stv.POGCRAZY}")
        else:
            await ctx.send(f"Revolver fires! {mention} lies dead in chat {const.Stv.Deadge}")

            await ctx.broadcaster.timeout_user(
                moderator=const.UserID.Bot, user=ctx.chatter.id, duration=30, reason="Lost in !russianroulette"
            )

    @commands.command(aliases=["seppuku"])
    async def vanish(self, ctx: Context) -> None:
        """💨 Vanish from chat by timing yourself out.

        Examples
        --------
        .. twitch-chat::

           AliceChatter: !vanish
           @system AliceChatter has been timed out for 1 second.
        """
        if ctx.chatter.moderator:
            if "seppuku" in ctx.message.text:
                msg = f"Emperor Kappa does not allow you this honour, {ctx.chatter.mention} (bcs you're a moderator)"
            else:
                msg = "Moderators can't vanish"
            await ctx.send(msg)
        else:
            await ctx.broadcaster.timeout_user(
                moderator=const.UserID.Bot, user=ctx.chatter.id, duration=1, reason="Used !vanish"
            )


async def setup(bot: Bot) -> None:
    """Load the module (twitchio entry point)."""
    await bot.add_component(ChannelFun(bot))
