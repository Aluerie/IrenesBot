# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Sphinx directive that renders a cheat-sheet table of a module's chat commands, straight from the bot's code."""

from __future__ import annotations

import importlib
import pkgutil
import re
from typing import TYPE_CHECKING, Any, ClassVar, override

from chat_command import IGNORED_GUARDS, PREFIX, describe_permissions, guard_names
from docutils import nodes
from numpydoc.docscrape import NumpyDocString
from sphinx import addnodes
from sphinx.transforms.post_transforms import SphinxPostTransform
from sphinx.util.docutils import SphinxDirective
from twitchio.ext import commands

from core import DevComponent
from utils.docs import command_anchor

if TYPE_CHECKING:
    from types import ModuleType

    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment
    from sphinx.util.typing import ExtensionMetadata

__all__ = ("CommandTable", "setup")

# Commands that are only a shorter name for another one say so in their docstring, e.g. `!add` for `!7tv add`.
# The table lists them as that command's aliases.
SHORTCUT_PATTERN = re.compile(r"Shortcut for ``!(?P<target>[^`]+)``")

# Commands with these guards are for the developer only, so the public cheat sheet leaves them out.
HIDDEN_GUARDS = {"is_owner"}

# Icons for the guards that limit when a command works rather than who can use it. Every other guard gets 🔒.
GUARD_ICONS = {"is_online": "🔴"}

# Marks the link of a group command, so `DropUndocumentedGroups` can find it.
GROUP_ATTRIBUTE = "irenesbot_command_group"


def _modules(name: str) -> list[ModuleType]:
    """Import the module ``name`` and, if it's a package, all of its submodules."""
    module = importlib.import_module(name)
    if not hasattr(module, "__path__"):
        return [module]
    submodules = sorted(info.name for info in pkgutil.iter_modules(module.__path__))
    return [module, *(importlib.import_module(f"{name}.{submodule}") for submodule in submodules)]


def _component_classes(name: str) -> list[type[commands.Component]]:
    """List the component classes of module ``name`` in the order their commands should be listed.

    A package's main component comes first with its mixins in its MRO order, e.g. ``MMRBot(LiveMatch, History, ...)``:
    the mixins' modules would only give the alphabetical order. Then the classes in the order they are defined.
    """
    modules = _modules(name)
    defined = [
        obj
        for module in modules
        for obj in vars(module).values()
        if isinstance(obj, type) and issubclass(obj, commands.Component) and obj.__module__ == module.__name__
    ]
    ordered = [cls for main in defined if main.__module__ == name for cls in main.__mro__]
    return [cls for cls in dict.fromkeys([*ordered, *defined]) if cls in defined and not issubclass(cls, DevComponent)]


def collect_commands(name: str) -> list[commands.Command[Any, Any]]:
    """Collect the public chat commands of the components in module ``name``, in the order they are defined."""
    found: dict[str, commands.Command[Any, Any]] = {}
    for cls in _component_classes(name):
        for attr in vars(cls).values():
            if isinstance(attr, commands.Command) and not HIDDEN_GUARDS.intersection(guard_names(attr)):
                found.setdefault(attr.qualified_name, attr)
    return list(found.values())


def summary(cmd: commands.Command[Any, Any]) -> str:
    """Get the first paragraph of the command's docstring, on one line."""
    first_paragraph = (cmd.help or "No description.").strip().split("\n\n", 1)[0]
    return " ".join(line.strip() for line in first_paragraph.splitlines())


def examples(cmd: commands.Command[Any, Any]) -> list[str]:
    """Get the ``Examples`` section of the command's docstring (usually a ``twitch-chat`` block), or ``[]``."""
    lines = NumpyDocString(cmd.help or "")["Examples"]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def restriction_badge(cmd: commands.Command[Any, Any]) -> str:
    """Get an icon for a command not everybody can use at any time, with who can use it in its tooltip, or ``""``.

    For example, ``:abbr:`🔒 (Broadcaster, moderators)``` renders 🔒 that shows "Broadcaster, moderators" on hover.
    """
    names = [name for name in guard_names(cmd) if name not in IGNORED_GUARDS]
    if not names:
        return ""
    icons = "".join(dict.fromkeys(GUARD_ICONS.get(name, "🔒") for name in names))
    return f":abbr:`{icons} ({describe_permissions(cmd)})`"


class CommandTable(SphinxDirective):
    """Render a table of the chat commands from a module: command with its aliases, description and examples.

    The description is the docstring's first paragraph, the examples are its ``Examples`` section.

    Commands that not everybody can use get an icon with a tooltip saying who can (see ``restriction_badge``).

    A command links to its section in the docs (see ``command_anchor``), and stays plain text if it has none.
    Group commands without a section are left out: they only list their subcommands, which are in the table anyway.

    Examples
    --------
    .. code-block:: rst

        .. command-table:: ext.public.fun
    """

    has_content = False
    required_arguments = 1

    @override
    def run(self) -> list[nodes.Node]:
        """Build the table nodes."""
        cmds = collect_commands(self.arguments[0])

        aliases: dict[str, list[str]] = {}
        for cmd in cmds:
            parent = f"{cmd.full_parent_name} " if cmd.full_parent_name else ""
            aliases[cmd.qualified_name] = [f"{PREFIX}{parent}{alias}" for alias in cmd.aliases]
        shown: list[commands.Command[Any, Any]] = []
        for cmd in cmds:
            match = SHORTCUT_PATTERN.search(cmd.help or "")
            if match and match["target"] in aliases:
                aliases[match["target"]] += [f"{PREFIX}{name}" for name in (cmd.name, *cmd.aliases)]
            else:
                shown.append(cmd)

        lines = [
            ".. list-table::",
            "   :widths: 2 4 5",
            "   :header-rows: 1",
            "   :class: command-table",
            "",
            "   * - Command",
            "     - Description",
            "     - Examples",
        ]
        for cmd in shown:
            lines.append(f"   * - ``{PREFIX}{cmd.qualified_name}`` {restriction_badge(cmd)}".rstrip())
            if alias_list := aliases[cmd.qualified_name]:
                lines.extend(("", "       .. rst-class:: command-aliases", ""))
                lines.append("       " + ", ".join(f"``{alias}``" for alias in alias_list))
            lines.append(f"     - {summary(cmd)}")
            example_lines = examples(cmd)
            if example_lines:
                lines.append("     -")
                lines.extend(f"       {line}" if line.strip() else "" for line in example_lines)
            else:
                lines.append("     - -")
        result = self.parse_text_to_nodes("\n".join(lines))

        # Turn each command's name into a link. It's done on the nodes because a `:ref:` whose text starts
        # with "!" (as every command does) is Sphinx's syntax for "don't link".
        rows = [row for table in result for row in table.findall(nodes.row)][1:]  # without the header
        for row, cmd in zip(rows, shown, strict=True):
            literal = next(row[0].findall(nodes.literal))
            xref = addnodes.pending_xref(
                "",
                literal.deepcopy(),
                refdomain="std",
                reftype="ref",
                reftarget=command_anchor(cmd.qualified_name),
                refexplicit=True,
                refwarn=True,
                refdoc=self.env.docname,
            )
            xref[GROUP_ATTRIBUTE] = isinstance(cmd, commands.Group)
            literal.replace_self(xref)
        return result


class DropUndocumentedGroups(SphinxPostTransform):
    """Remove the rows of group commands that have no section in the docs, e.g. ``!7tv cycle``."""

    default_priority = 5  # before Sphinx resolves the references (10)
    builders: ClassVar = ()  # every builder  # ty: ignore[incompatible-attribute-override]

    @override
    def run(self, **kwargs: Any) -> None:
        labels = self.env.get_domain("std").anonlabels  # ty: ignore[missing-attribute]
        for xref in list(self.document.findall(addnodes.pending_xref)):
            if xref.get(GROUP_ATTRIBUTE) and xref["reftarget"] not in labels:
                row = xref.parent
                while not isinstance(row, nodes.row):
                    row = row.parent
                row.parent.remove(row)


def keep_undocumented_commands_as_text(
    app: Sphinx,  # ruff: ignore[unused-function-parameter]
    env: BuildEnvironment,  # ruff: ignore[unused-function-parameter]
    node: nodes.Element,
    contnode: nodes.Element,
) -> nodes.Element | None:
    """Show a command from a ``command-table`` without its own section in the docs as plain text.

    Other links to commands still fail the build when they are broken.
    """
    return contnode if GROUP_ATTRIBUTE in node else None


def setup(app: Sphinx) -> ExtensionMetadata:
    """Register the directive (Sphinx entry point)."""
    app.add_directive("command-table", CommandTable)
    app.add_post_transform(DropUndocumentedGroups)
    app.connect("missing-reference", keep_undocumented_commands_as_text)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
