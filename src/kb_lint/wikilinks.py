"""Locate wiki-links in Markdown prose, keeping original line numbers."""

from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.front_matter import front_matter_plugin

_WIKI_LINK = re.compile(r"\[\[([^\[\]\n]+)\]\]")
_HTML_TAG = re.compile(r"<(/?)([a-zA-Z][\w-]*)\b")
_VOID_TAGS = set("area base br col embed hr img input link meta param source track wbr".split())


def _wiki_link(state: StateInline, silent: bool) -> bool:
    """Recognize a link before Markdown consumes the brackets as a link label."""
    match = _WIKI_LINK.match(state.src, state.pos, state.posMax)
    if not match:
        return False
    if not silent:
        token = state.push("wiki_link", "", 0)
        token.content = match.group(1)
        token.meta["offset"] = state.pos
    state.pos = match.end()
    return True


_MARKDOWN = (
    MarkdownIt()
    .enable("table")
    .use(front_matter_plugin)
    .use(dollarmath_plugin, allow_digits=False, double_inline=True)
)
_MARKDOWN.inline.ruler.before("link", "wiki_link", _wiki_link)


def find_wiki_links(raw: str) -> list[tuple[int, str]]:
    """Return (line, target) pairs for prose in headings, paragraphs, lists and quotes."""
    if "[[" not in raw:
        return []

    links: list[tuple[int, str]] = []
    blocks = _MARKDOWN.parse(raw)
    for i, block in enumerate(blocks):
        if block.type != "inline" or not block.map:
            continue
        if blocks[i - 1].type not in {"paragraph_open", "heading_open"}:
            continue  # Table cells are inline tokens too.

        line = block.map[0] + 1
        offset = 0
        html: list[str] = []
        for token in block.children or []:
            if token.type == "html_inline":
                # Markdown parses the text between inline HTML tags as ordinary prose.
                tag = _HTML_TAG.match(token.content)
                if tag:
                    name = tag.group(2).lower()
                    if tag.group(1):
                        if html and html[-1] == name:
                            html.pop()
                    elif name not in _VOID_TAGS and not token.content.endswith("/>"):
                        html.append(name)
            elif token.type == "wiki_link" and not html:
                # Count original newlines, including those normalized inside code spans.
                pos = token.meta["offset"]
                line += block.content.count("\n", offset, pos)
                offset = pos
                links.append((line, token.content))
    return links
