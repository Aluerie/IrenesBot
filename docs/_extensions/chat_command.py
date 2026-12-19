# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Chat-command directive.

This is all quite badly coded but idk how to make it better.
"""

import html
import inspect
import typing
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, override

from docutils import nodes
from numpydoc.docscrape import NumpyDocString
from sphinx.ext.autodoc import MethodDocumenter
from sphinx.util.logging import getLogger
from twitch_chat import BROADCASTER, MODERATOR

from utils.docs import command_anchor, describe_cooldowns

if TYPE_CHECKING:
    from docutils.statemachine import StringList
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata
    from twitchio.ext import commands

log = getLogger(__name__)


def is_flag_converter(annotation: Any) -> bool:
    """Whether a command parameter's annotation is a ``commands.FlagConverter`` subclass."""
    return isinstance(annotation, type) and hasattr(annotation, "__commands_is_flag__")


PREFIX = "!"

# The groups of people a guard lets use a command: the text, and the icon in front of it on the command's page.
WHO_GROUPS: dict[str, tuple[str, str]] = {
    "broadcaster": ("broadcaster", f'<img class="who-badge" src="{BROADCASTER[1]}" alt="" title="{BROADCASTER[0]}">'),
    "moderators": ("moderators", f'<img class="who-badge" src="{MODERATOR[1]}" alt="" title="{MODERATOR[0]}">'),
    "editors": ("7tv editors", '<span class="who-7tv" title="7TV"></span>'),
    "live": ("while the stream is live", '<span class="who-live" title="Live"></span>'),
    "everybody": ("everybody", ""),
    "adder": ("a person who added the emote", ""),
    "irene": ("only Irene", ""),
    "notable": ("@Irene and @Xasthurize", ""),
}

GUARD_GROUPS = {
    "is_moderator": ["broadcaster", "moderators"],
    "is_online": ["everybody", "live"],
    "is_owner": ["irene"],
    "is_broadcaster": ["broadcaster"],
    "is_broadcaster_or_dev": ["broadcaster"],
    "_is_broadcaster_dev_or_editor_predicate": ["broadcaster", "editors"],
    "is_broadcaster_dev_editor_or_adder": ["broadcaster", "editors", "adder"],
    "is_allowed_to_add_notable": ["notable"],
}


def guard_names(cmd: commands.Command[Any, Any]) -> list[str]:
    """Names of a command's guards, e.g. ``["is_moderator"]``."""
    return [getattr(guard, "__qualname__", "unknown_guard").removesuffix(".<locals>.predicate") for guard in cmd.guards]


# Guards that don't limit who can use a command, e.g. `is_production` only turns commands off while Irene tests the bot.
IGNORED_GUARDS = {"is_production"}


def _describe_guard(name: str, *, icons: bool) -> str:
    """Who a guard lets use a command, e.g. ``Broadcaster, moderators``, with the groups' icons as RST if asked."""
    if name not in GUARD_GROUPS:
        return name
    parts = []
    for index, key in enumerate(GUARD_GROUPS[name]):
        text, icon = WHO_GROUPS[key]
        text = text[0].upper() + text[1:] if index == 0 else text
        parts.append(f":command-who:`{key}` {text}" if icons and icon else text)
    return ", ".join(parts)


def describe_permissions(cmd: commands.Command[Any, Any], *, icons: bool = False) -> str:
    """Who can use the command, for people, e.g. ``Broadcaster, moderators``.

    With ``icons``, it's RST with each group's icon in front, e.g. the broadcaster's badge, for the command's page.
    """
    names = [name for name in guard_names(cmd) if name not in IGNORED_GUARDS]
    return "; ".join(_describe_guard(name, icons=icons) for name in names) or "Everybody"


def who_role(
    _name: str, _rawtext: str, text: str, *_args: Any, **_kwargs: Any
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role ``:command-who:`broadcaster```: the icon of a group from ``WHO_GROUPS``, e.g. the broadcaster's badge."""
    return [nodes.raw("", WHO_GROUPS[text][1], format="html")], []


# What an argument's annotation means for people in chat, by the type's name. Others, e.g. ``bool``, show no type.
TYPE_WORDS = {"str": "text", "int": "number", "float": "number", "User": "Twitch user", "PartialUser": "Twitch user"}


def describe_type(annotation: Any) -> str:
    """Describe what an argument takes, e.g. ``number`` for ``int``, ``Twitch user`` for ``twitchio.User | None``."""
    options = [arg for arg in typing.get_args(annotation) if arg is not type(None)] or [annotation]
    words = (TYPE_WORDS.get(getattr(option, "__name__", ""), "") for option in options)
    return " or ".join(dict.fromkeys(word for word in words if word))


@dataclass
class Argument:
    """A command's argument, as its page shows it: the name in the usage syntax and the facts under its description."""

    shown: str  # e.g. ``<number>``, ``[text]``, ``--to``
    facts: str  # e.g. ``number · optional, default 1 · also -n``


def _argument(shown: str, annotation: Any, *, optional: bool, default: Any, aliases: list[str]) -> Argument:
    optional_text = "optional"
    # Defaults like ``""``, ``None`` and ``False`` only mean "not given": only show ones that say something.
    # Not ``in (None, "", False)``: ``0 == False``, and a default of 0 says something.
    if optional and default is not None and default is not False and not (isinstance(default, str) and not default):
        optional_text += f", default {default}"
    facts = [
        describe_type(annotation),
        optional_text if optional else "",
        # As code, so Sphinx's smart quotes don't turn ``--to`` into an en dash.
        "also " + ", ".join(f"``{alias}``" for alias in aliases) if aliases else "",
    ]
    return Argument(shown, " \u00b7 ".join(fact for fact in facts if fact))


def command_arguments(cmd: commands.Command[Any, Any]) -> dict[str, Argument]:
    """Collect a command's arguments, by the names its docstring gives them.

    That's ``number`` for an argument, ``<text>`` for a positional flag and ``--to`` for a flag.
    """
    arguments: dict[str, Argument] = {}
    for name, param in cmd.parameters.items():
        if not is_flag_converter(param.annotation):
            optional = param.default is not inspect.Parameter.empty
            shown = f"[{name}]" if optional else f"<{name}>"
            arguments[name] = _argument(shown, param.annotation, optional=optional, default=param.default, aliases=[])
            continue
        converter: type[commands.FlagConverter] = param.annotation
        # The first prefix is the main one, e.g. ``--``: ``__commands_flag_prefixes__`` has the rest, e.g. ``-``.
        prefixes: tuple[str, ...] = converter.__commands_flag_prefixes__
        long, short = prefixes[0], min(prefixes, key=len)
        for flag in converter.get_flags().values():
            optional = not flag.required
            if flag.positional:
                key, shown = f"<{flag.name}>", f"[{flag.name}]" if optional else f"<{flag.name}>"
            else:
                key = shown = f"{long}{flag.name}"
            # One-letter aliases take the short prefix, e.g. ``-t``. Skip ones that are only the name in another
            # spelling, e.g. ``remove_only`` for ``remove-only``.
            spellings = {flag.name.replace("_", "-")}
            aliases = []
            for alias in flag.aliases:
                if alias.replace("_", "-") not in spellings:
                    spellings.add(alias.replace("_", "-"))
                    aliases.append(f"{short if len(alias) == 1 else long}{alias}")
            # A switch (``bool`` flag) is optional by nature: it's on or off.
            switch = bool in (typing.get_args(flag.annotation) or (flag.annotation,))
            arguments[key] = _argument(
                shown, flag.annotation, optional=optional and not switch, default=flag.default, aliases=aliases
            )
    return arguments


class ChatCommandDocumenter(MethodDocumenter):
    """Chat Command Documenter."""

    objtype = "chatcommand"
    directivetype = MethodDocumenter.objtype
    content_indent = ""

    def _emit(self, *lines: str) -> None:
        source = self.get_sourcename()
        for line in lines:
            self.add_line(line, source)

    def _add_header(self, cmd: commands.Command[Any, Any]) -> None:
        command_name = f"{PREFIX}{cmd.qualified_name}"
        self._emit(
            # A label, so `!help <command>` can link here: the automatic anchors aren't stable,
            # e.g. `!commands` would get `#id1` because the page's "Commands" heading took `#commands`.
            f".. _{command_anchor(cmd.qualified_name)}:",
            "",
            command_name,
            "-" * len(command_name),
        )

    @staticmethod
    def _flags_syntax(converter: type[commands.FlagConverter]) -> str:
        """Usage syntax of a flag converter, e.g. ``<text> [--to <to>] [--recreate]``."""
        prefix: str = converter.__commands_flag_prefix__
        delimiter: str = converter.__commands_flag_delimiter__
        positional: list[str] = []
        others: list[str] = []
        for flag in converter.get_flags().values():
            if flag.positional:
                positional.append(f"[{flag.name}]" if not flag.required else f"<{flag.name}>")
                continue
            text = f"{prefix}{flag.name}" if flag.switch else f"{prefix}{flag.name}{delimiter}<{flag.name}>"
            others.append(text if flag.required else f"[{text}]")
        return " ".join(positional + others)

    def _add_syntax(self, cmd: commands.Command[Any, Any]) -> None:
        command_name = f"{PREFIX}{cmd.qualified_name}"
        parts = [
            self._flags_syntax(param.annotation)
            if is_flag_converter(param.annotation)
            else (f"[{name}]" if param.default is not inspect.Parameter.empty else f"<{name}>")
            for name, param in cmd.parameters.items()
        ]
        params = " " + " ".join(part for part in parts if part) if parts else ""
        self._emit(
            ".. code-block::",
            "   :caption: Usage Syntax",
            "   :class: command-syntax",
            "",
            f"   {command_name}{params}",
            "",
        )

    @staticmethod
    def _meta_lines(cmd: commands.Command[Any, Any]) -> list[str]:
        """Show who can use the command, its cooldown and aliases, one per line, apart from the description."""
        lines = [
            ".. rst-class:: command-meta",
            "",
            f":Who can use: {describe_permissions(cmd, icons=True)}",
            f":Cooldown: {describe_cooldowns(cmd)}",
        ]
        if cmd.aliases:
            parent = f"{cmd.full_parent_name} " if cmd.full_parent_name else ""
            aliases = ", ".join(f"``{PREFIX}{parent}{alias}``" for alias in cmd.aliases)
            lines.append(f":Aliases: {aliases}")
        return [*lines, ""]

    @staticmethod
    def _description_lines(doc: NumpyDocString) -> list[str]:
        """Show the docstring's summary as plain text, not a box: it's usually one sentence."""
        summary, extended = doc["Summary"], doc["Extended Summary"]
        return [*summary, "", *extended, ""] if extended else [*summary, ""]

    @staticmethod
    def _arguments_lines(cmd: commands.Command[Any, Any], doc: NumpyDocString) -> list[str]:
        """Show the arguments in two columns, names left and descriptions right, under a small label.

        Under each description, a muted line says what the argument takes, from the code: its type, whether it's
        optional and its default, and a flag's short aliases.
        """
        if not doc["Parameters"]:
            return []
        arguments = command_arguments(cmd)
        lines = [
            ".. rubric:: Arguments",
            "   :class: command-label",
            "",
            ".. rst-class:: command-args",
            "",
        ]
        for param in doc["Parameters"]:
            argument = arguments.get(param.name)
            # Flags are documented as ``--flag``, positional flags as ``<name>``: show those names as they are.
            fallback = param.name if param.name.startswith(("-", "<")) else f"<{param.name}>"
            lines.append(f"``{argument.shown if argument else fallback}``")
            lines.extend(f"   {line}" if line else "" for line in param.desc or [""])
            if argument and argument.facts:
                lines += ["", "   .. rst-class:: command-arg-facts", "", f"   {argument.facts}"]
            lines.append("")
        return lines

    def _add_body(self, cmd: commands.Command[Any, Any], doc: NumpyDocString) -> None:
        """Show the text (who can use, description, arguments) on the left and the chat example on the right.

        The example is the docstring's ``Examples`` section: a ``twitch-chat`` block with the command and the bot's
        answer. Put it in the command's docstring, not in the ``.rst`` page, so it sits next to the code that answers.
        See ``ext.public.mmrbot.live.LiveMatch.lead`` for one. Without an example the text takes the whole width.
        """
        text = [*self._meta_lines(cmd), *self._description_lines(doc), *self._arguments_lines(cmd, doc)]
        if not doc["Examples"]:
            self._emit(*text)
            return
        self._emit(
            ".. container:: command-body",
            "",
            "   .. container:: command-text",
            "",
            *(f"      {line}" if line else "" for line in text),
            "   .. container:: command-example",
            "",
            *(f"      {line}" if line else "" for line in doc["Examples"]),
            "",
        )

    @override
    def add_directive_header(self, sig: str) -> None:
        cmd: commands.Command[Any, Any] = self.parent.__dict__.get(self.object_name, self.object)

        self._add_header(cmd)
        self._add_syntax(cmd)
        self._add_body(cmd, NumpyDocString(cmd.help or "No Description."))

    @override
    def format_signature(self, **kwargs: Any) -> str:
        return ""

    @override
    def add_content(self, more_content: StringList | None) -> None:
        """Add nothing: the header already shows the docstring's sections, examples included."""


def describe_page(
    _app: Sphinx, _pagename: str, _templatename: str, context: dict[str, Any], doctree: nodes.document | None
) -> None:
    """Describe a page of commands by its intro paragraph, for link previews (Discord, search engines).

    ``sphinxext.opengraph`` would take the page's text up to 200 characters, which runs into the first command:
    "...stream. ☝️ Commands:!calc: Usage Syntax, Who can use, Everybody,, Cooldown, None,,". Runs before it.
    """
    if doctree is None or not any("command-syntax" in node["classes"] for node in doctree.findall(nodes.literal_block)):
        return
    page = next(doctree.findall(nodes.section), None)
    intro = next((child for child in page.children if isinstance(child, nodes.paragraph)), None) if page else None
    if intro is None:
        return
    description = " ".join(intro.astext().split())
    context["meta"] = {**(context.get("meta") or {}), "og:description": description}
    # opengraph adds no ``<meta name="description">`` of its own when the page has one.
    meta_tag = f'<meta name="description" content="{html.escape(description)}" />'
    context["metatags"] = f"{context.get('metatags', '')}\n{meta_tag}"


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set up. Framework of Sphinx."""
    app.setup_extension("sphinx.ext.autodoc")  # Require autodoc extension
    app.add_autodocumenter(ChatCommandDocumenter)
    app.add_role("command-who", who_role)
    app.connect("html-page-context", describe_page, priority=400)  # Before sphinxext.opengraph's 500
    return {
        "parallel_read_safe": True,
    }
