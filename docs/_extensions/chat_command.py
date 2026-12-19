# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Chat-command directive.

This is all quite badly coded but idk how to make it better.
"""

from typing import TYPE_CHECKING, Any, override

from numpydoc.docscrape import NumpyDocString
from sphinx.ext.autodoc import MethodDocumenter
from sphinx.util.logging import getLogger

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

GUARD_NOTE_MAPPING = {
    "is_moderator": "Broadcaster, moderators",
    "is_online": "Everybody, while the stream is live",
    "is_owner": "Only Irene",
    "is_broadcaster": "Broadcaster",
    "is_broadcaster_or_dev": "Broadcaster",
    "_is_broadcaster_dev_or_editor_predicate": "Broadcaster, 7tv editors",
    "is_broadcaster_dev_editor_or_adder": ("Broadcaster, 7tv editors, a person who added the emote"),
    "is_allowed_to_add_notable": "@Irene and @Xasthurize",
}


def guard_names(cmd: commands.Command[Any, Any]) -> list[str]:
    """Names of a command's guards, e.g. ``["is_moderator"]``."""
    return [getattr(guard, "__qualname__", "unknown_guard").removesuffix(".<locals>.predicate") for guard in cmd.guards]


# Guards that don't limit who can use a command, e.g. `is_production` only turns commands off while Irene tests the bot.
IGNORED_GUARDS = {"is_production"}


def describe_permissions(cmd: commands.Command[Any, Any]) -> str:
    """Who can use the command, for people, e.g. ``Broadcaster, moderators``."""
    names = [name for name in guard_names(cmd) if name not in IGNORED_GUARDS]
    return "; ".join(GUARD_NOTE_MAPPING.get(name, name) for name in names) or "Everybody"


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
                positional.append(f"<{flag.name}>")
                continue
            text = f"{prefix}{flag.name}" if flag.switch else f"{prefix}{flag.name}{delimiter}<{flag.name}>"
            others.append(text if flag.required else f"[{text}]")
        return " ".join(positional + others)

    def _add_syntax(self, cmd: commands.Command[Any, Any]) -> None:
        command_name = f"{PREFIX}{cmd.qualified_name}"
        parts = [
            self._flags_syntax(param.annotation) if is_flag_converter(param.annotation) else f"<{name}>"
            for name, param in cmd.parameters.items()
        ]
        params = " " + " ".join(part for part in parts if part) if parts else ""
        self._emit(
            ".. code-block::",
            "   :caption: Usage Syntax",
            "",
            f"   {command_name}{params}",
            "",
        )

    def _add_aliases(self, cmd: commands.Command[Any, Any]) -> None:
        to_emit: list[str] = []
        if cmd.aliases:
            parent = f"{cmd.full_parent_name} " if cmd.full_parent_name else ""
            aliases = ", ".join(f"``{PREFIX}{parent}{alias}``" for alias in cmd.aliases)
            to_emit += [
                ".. admonition:: Aliases",
                "   :class: dropdown",
                "",
                f"   {aliases}",
            ]
        to_emit.append("")
        self._emit(*to_emit)

    def _add_permissions_cooldown(self, cmd: commands.Command[Any, Any]) -> None:
        permissions = describe_permissions(cmd)
        self._emit(
            ".. grid:: 1 1 2 3",
            "   :gutter: 2",
            "   :padding: 0",
            "   :class-container: surface",
            "",
            "   .. grid-item-card:: :octicon:`lock` Who can use",
            "",
            f"      {permissions}",
            "",
            "   .. grid-item-card:: :octicon:`clock` Cooldown",
            "",
            f"      {describe_cooldowns(cmd)}",
            "",
        )

    def _add_description(self, doc: NumpyDocString) -> None:
        summary, extended = doc["Summary"], doc["Extended Summary"]
        body = [*summary, "", *extended] if extended else summary
        self._emit(
            ".. admonition:: Description",
            "   :class: note",
            "",
            *(f"   {line}" for line in body),
            "",
        )

    def _add_arguments(self, doc: NumpyDocString) -> None:
        if not doc["Parameters"]:
            return
        lines = [
            ".. admonition:: Arguments",
            "   :class: tip",
            "",
        ]
        for param in doc["Parameters"]:
            first, *rest = param.desc or [""]
            # Flags are documented as ``--flag``, positional flags as ``<name>``: show those names as they are.
            name = param.name if param.name.startswith(("-", "<")) else f"<{param.name}>"
            lines.append(f"   * ``{name}`` - {first}")
            lines.extend(f"     {line}" for line in rest)
            lines.append("")
        self._emit(*lines)

    def _add_examples(self, doc: NumpyDocString) -> None:
        if not doc["Examples"]:
            return
        lines = [
            ".. admonition:: Examples",
            "   :class: caution",
            "",
        ]
        lines.extend(f"   {line}" for line in doc["Examples"])
        lines.append("")
        self._emit(*lines)

    @override
    def add_directive_header(self, sig: str) -> None:
        cmd: commands.Command[Any, Any] = self.parent.__dict__.get(self.object_name, self.object)

        self._add_header(cmd)
        self._add_syntax(cmd)
        self._add_aliases(cmd)
        self._add_permissions_cooldown(cmd)

        help_ = cmd.help or "No Description."
        doc = NumpyDocString(help_)

        self._add_description(doc)
        self._add_arguments(doc)
        self._add_examples(doc)

    @override
    def format_signature(self, **kwargs: Any) -> str:
        return ""

    @override
    def add_content(
        self,
        more_content: StringList | None,
    ) -> None:
        """Show the directive's own content, e.g. a ``twitch-chat`` example, under the generated sections.

        Examples
        --------
        .. code-block:: rst

            .. autochatcommand:: ext.public.mmrbot.MMRBot.lead

               .. twitch-chat::

                  Irene_Adler__: !lead
                  IrenesBot: Radiant is leading by 8.1k
        """
        if not more_content:
            return
        self.add_line(".. admonition:: Example", self.get_sourcename())
        self.add_line("   :class: caution", self.get_sourcename())
        self.add_line("", self.get_sourcename())
        for line, (source, offset) in zip(more_content.data, more_content.items, strict=True):
            self.add_line(f"   {line}" if line else "", source, offset)
        self.add_line("", self.get_sourcename())


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set up. Framework of Sphinx."""
    app.setup_extension("sphinx.ext.autodoc")  # Require autodoc extension
    app.add_autodocumenter(ChatCommandDocumenter)
    return {
        "parallel_read_safe": True,
    }
