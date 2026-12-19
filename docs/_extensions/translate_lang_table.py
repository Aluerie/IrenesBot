# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Sphinx directive that renders the list of languages ``!translate`` supports."""

from __future__ import annotations

import operator
from typing import TYPE_CHECKING, override

from sphinx.util.docutils import SphinxDirective

from shared.translate import LANGUAGES

if TYPE_CHECKING:
    from docutils import nodes
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

__all__ = ("LanguageTable", "setup")


class LanguageTable(SphinxDirective):
    """Render ``shared.translate.LANGUAGES`` as a list of codes and names, sorted by name.

    The list flows into as many columns as the width allows (``.translate-languages`` in ``custom.css``),
    reading alphabetically top to bottom, then left to right, so it fits narrow screens too.

    Examples
    --------
    .. code-block:: rst

        .. language-table::
    """

    has_content = False

    @override
    def run(self) -> list[nodes.Node]:
        """Build the list nodes."""
        languages = sorted(LANGUAGES.items(), key=operator.itemgetter(1))
        lines = [".. rst-class:: translate-languages", ""]
        lines.extend(f"- ``{code}`` {name.capitalize()}" for code, name in languages)
        return self.parse_text_to_nodes("\n".join(lines))


def setup(app: Sphinx) -> ExtensionMetadata:
    """Register the directive (Sphinx entry point)."""
    app.add_directive("language-table", LanguageTable)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
