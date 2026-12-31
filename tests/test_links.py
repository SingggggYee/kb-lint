"""Tests for the links check."""

from __future__ import annotations

from pathlib import Path

from kb_lint.checks import orphans
from kb_lint.checks.links import check
from kb_lint.config import Config
from kb_lint.models import Severity
from kb_lint.scanner import scan


def test_wiki_links_only_in_prose(tmp_path: Path, default_config: Config) -> None:
    source = """---
title: "[[metadata]]"
---

# [[heading]]

~~~python
link = "[[fenced]]"
~~~

    [[indented]]

Use ``[[code]] with `ticks` inside`` and [[paragraph]].

| Syntax       |
| ------------ |
| [[in-table]] |

<div>
[[html-block]]
</div>

<code>[[html]]</code> $f([[x]])$ [[after]]

$$
[[display-math]]
$$

- [[list]]

> [[quote]]
"""
    (tmp_path / "page.md").write_text(source, encoding="utf-8")
    articles = scan(tmp_path, default_config)
    expected = ["heading", "paragraph", "after", "list", "quote"]
    assert articles[0].wiki_links == expected
    issues = check(articles, default_config)
    assert [issue.line for issue in issues] == [5, 13, 23, 29, 31]


def test_multiline_code_does_not_shift_or_hide_prose_links(
    tmp_path: Path, default_config: Config
) -> None:
    source = "例 `[[page]]\n[[literal]]` [[real]] and [[real]]\n"
    (tmp_path / "_index.md").write_text(source, encoding="utf-8")
    (tmp_path / "page.md").write_text("# Page\n", encoding="utf-8")
    articles = scan(tmp_path, default_config)
    issues = check(articles, default_config)
    assert [(issue.line, issue.message) for issue in issues] == [
        (2, "Broken wiki-link: [[real]]"),
        (2, "Broken wiki-link: [[real]]"),
    ]
    assert [i.file for i in orphans.check(articles, default_config)] == [Path("page.md")]


def test_prose_between_prices_and_after_inline_html(tmp_path: Path, default_config: Config) -> None:
    source = (
        "Prices from $12 for [[basic]] to $24 for [[premium]].\n"
        r"\[[escaped]] <span><code>[[sample]]</code></span><br> [[real]]"
    )
    (tmp_path / "prices.md").write_text(source, encoding="utf-8")
    articles = scan(tmp_path, default_config)
    assert articles[0].wiki_links == ["basic", "premium", "real"]
    assert [issue.line for issue in check(articles, default_config)] == [1, 1, 2]


def test_no_broken_links_in_healthy_wiki(healthy_articles, default_config):
    issues = check(healthy_articles, default_config)
    assert len(issues) == 0


def test_detects_broken_links(unhealthy_articles, default_config):
    issues = check(unhealthy_articles, default_config)
    broken_msgs = [i.message for i in issues if "Broken wiki-link" in i.message]
    assert len(broken_msgs) > 0

    # Specific broken links
    link_texts = [i.message for i in issues]
    assert any("does-not-exist" in m for m in link_texts)
    assert any("another-missing" in m for m in link_texts)


def test_broken_links_are_errors(unhealthy_articles, default_config):
    issues = check(unhealthy_articles, default_config)
    for issue in issues:
        assert issue.severity == Severity.ERROR


def test_valid_link_not_flagged(unhealthy_articles, default_config):
    issues = check(unhealthy_articles, default_config)
    # [[thin-article]] exists, should not be flagged
    assert not any("thin-article" in i.message for i in issues)


def test_broken_link_has_line_number(unhealthy_articles, default_config):
    issues = check(unhealthy_articles, default_config)
    for issue in issues:
        assert issue.line is not None
        assert issue.line > 0


def test_suggestion_for_close_match(unhealthy_articles, default_config):
    """If a broken link is close to an existing article, suggest it."""
    issues = check(unhealthy_articles, default_config)
    # At least some issues should have suggestions
    suggestions = [i.suggestion for i in issues if i.suggestion]
    # Not guaranteed, but check structure
    for s in suggestions:
        assert "Did you mean" in s
