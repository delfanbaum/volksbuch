import pytest
from test_cli import run, texts

from volksbuch.markdown import convert_markdown
from volksbuch.source import SourceError, SourceFormat, read_source

BOOK = """\
---
title: Title
subtitle: 'Sub: more'
author: [Ann, Bob]
doctype: book
---
"""


def body(text):
    return convert_markdown(text).body.strip()


def html(text):
    return read_source(text.encode(), SourceFormat.MARKDOWN, ".").html


def pages(text, *options):
    result = run("--from", "markdown", *options, stdin=text.encode())
    assert result.stderr == b""
    return texts(result.stdout)


def test_a_book():
    text = BOOK + "# One\n\nText\n\n## Part\n\nMore\n\n# Two\n\nEnd"
    title = "TitleSub:moreAnnandBob"
    assert pages(text) == [title, "OneTextPartMore2", "TwoEnd3"]


def test_an_article_takes_its_title_from_the_first_heading():
    text = "# Title: Sub\n\nText\n\n## One\n\nMore\n\n## Two\n\nEnd"
    assert pages(text) == ["TitleSubTextOneMoreTwoEnd1"]
    assert pages(text, "--make-default-cover")[0] == "TitleSub"


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("# A *b*\n\nText", "A <em>b</em>"),
        ("::: front-cover\n# Cover\n:::\n\n# Title", "Title"),
        ("---\ntitle: 1984\n---\n# Heading", "1984"),
        ("# One\n\n# Two", ""),
        ("Text\n\n# One", ""),
        ("## One\n\n# Two", ""),
        ("> # Quoted", ""),
        ("", ""),
    ],
)
def test_finding_the_title(text, title):
    assert convert_markdown(text).title == title


def test_poems_start_pages():
    poem = "# {0}\n\n```verse\nline\n```\n\n"
    assert pages(poem.format("A") + poem.format("B")) == ["Aline1", "Bline2"]


def test_sections_nest_one_level_at_a_time():
    text = "# A\n\n#### B\n\n## C\n\n# A"
    html = body(text)
    assert html.count("<section") == html.count("</section>") == 4
    ids = ['sect1" id="a"', 'sect2" id="b"', 'sect2" id="c"', 'sect1" id="a-1"']
    positions = [html.index(id) for id in ids]
    assert positions == sorted(positions)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "```verse\n  a *b\nc* <3\n\nd\n```",
            "  a <em>b\nc</em> &lt;3\n\nd</pre>",
        ),
        ('```verse\n"a\nb"\n```', '<pre data-type="verse">“a\nb”</pre>'),
        ("```verse Ann, *B*\nx\n```", 'attribution">Ann, <em>B</em></p>'),
        ("```python\n<a>\n```", 'code-language="python">&lt;a&gt;'),
        ('It\'s -- "so"...', "<p>It’s – “so”…</p>"),
        ("A[^x].\n\n[^x]: *Note*.", 'footnote"><em>Note</em>.</span>.</p>'),
        ("A^[Note].", '<span data-type="footnote">Note</span>'),
        ('![a](b.png "C & D")', "<figcaption>C &amp; D</figcaption></figure>"),
        ("Text ![a](b.png)", '<p>Text <img src="b.png" alt="a" /></p>'),
        ("::: back-cover\nHi\n:::", '<section class="back-cover">\n<p>Hi</p>'),
        ('<p class="x">Raw</p>', '<p class="x">Raw</p>'),
    ],
)
def test_conversions(text, expected):
    assert expected in body(text)


@pytest.mark.parametrize(
    ("front_matter", "message"),
    [
        ("title: [", "front matter is not valid"),
        ("just words", "names and values"),
        ("doctype: novel", "novel"),
    ],
)
def test_front_matter_mistakes_are_explained(front_matter, message):
    with pytest.raises(SourceError, match=message):
        html(f"---\n{front_matter}\n---\n\nText")


def test_metadata():
    document = html(BOOK.replace("doctype", "lang: fr\ndoctype") + "Text")
    assert '<html lang="fr">' in document
    assert "<title>Title: Sub: more</title>" in document
    assert 'content="Ann and Bob"' in document
