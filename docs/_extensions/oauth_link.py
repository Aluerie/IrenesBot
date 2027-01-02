# Copyright (C) 2020-present, Irene Adler 💜 (@Aluerie).
# Licensed under MPL-2.0, see the LICENSE file for details.
"""Sphinx directive that renders the bot's OAuth links straight from its code."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, get_args, override

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.util.docutils import SphinxDirective

from core.bot import AdapterEnum
from core.subscriptions import OAuthAccount, get_oauth_urls

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

__all__ = ("OAuthLink", "setup")


class OAuthLink(SphinxDirective):
    """Render the OAuth link for one kind of account, built by ``core.subscriptions.get_oauth_urls``.

    The argument is the account kind: ``bot``, ``public`` or ``personal``.
    The ``:adapter:`` option picks the domain: ``remote`` (default) or ``local``.

    Examples
    --------
    .. code-block:: rst

        .. oauth-link:: personal
           :adapter: local
    """

    required_arguments = 1
    option_spec: ClassVar = {  # ty: ignore[incompatible-attribute-override]
        "adapter": lambda argument: directives.choice(argument, [adapter.name for adapter in AdapterEnum]),
    }

    @override
    def run(self) -> list[nodes.Node]:
        """Build the link nodes."""
        account = self.arguments[0]
        accounts = get_args(OAuthAccount.__value__)
        if account not in accounts:
            msg = f"Unknown OAuth account {account!r}, expected one of: {', '.join(accounts)}."
            raise self.error(msg)

        adapter = AdapterEnum[self.options.get("adapter", AdapterEnum.remote.name)]
        url = get_oauth_urls(adapter.domain)[account]
        return [nodes.paragraph("", "", nodes.reference(url, url, refuri=url))]


def setup(app: Sphinx) -> ExtensionMetadata:
    """Register the directive (Sphinx entry point)."""
    app.add_directive("oauth-link", OAuthLink)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
