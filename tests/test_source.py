import re

import pytest
from test_cli import EXAMPLES, run, texts

from volksbuch.source import (
    SourceError,
    SourceFormat,
    _contents,
    read_source,
)

POEM = EXAMPLES / "a-visit-from-st-nicholas" / "a-visit-from-st-nicholas"
BOOK = "= Title: Sub\nAnn A\n:doctype: book\n\n"
ARTICLE = "= Title: Sub\nAnn A\n\n"


def convert(text, base_dir="."):
    return read_source(text.encode(), SourceFormat.ASCIIDOC, base_dir).html


def adoc(text, *options):
    result = run("--from", "asciidoc", *options, stdin=text.encode())
    assert result.stderr == b""
    return texts(result.stdout)


@pytest.mark.parametrize(
    ("name", "format"),
    [
        ("a.adoc", "asciidoc"),
        ("a.ASCIIDOC", "asciidoc"),
        ("a.asc", "asciidoc"),
        ("a.md", "markdown"),
        ("a.markdown", "markdown"),
        ("a.html", "htmlbook"),
        ("a", "htmlbook"),
    ],
)
def test_the_format_is_guessed_from_the_name(tmp_path, name, format):
    assert SourceFormat.of(tmp_path / name) == format


def test_a_book_has_a_title_page_and_chapters():
    pages = adoc(BOOK + "== One\n\nText\n\n=== Part\n\nMore\n\n== Two\n\nEnd")
    assert pages == ["TitleSubAnnA", "OneTextPartMore2", "TwoEnd3"]


def test_a_book_can_have_parts():
    pages = adoc(BOOK + "= Part\n\n== One\n\nText")
    assert pages == ["TitleSubAnnA", "Part", "OneText3"]


def test_an_article_starts_with_its_title_and_flows_on():
    pages = adoc(ARTICLE + "Text\n\n== One\n\nMore\n\n== Two\n\nEnd")
    assert pages == ["TitleSubAnnATextOneMoreTwoEnd1"]


def test_an_article_has_running_heads_after_its_first_page():
    pages = adoc(ARTICLE + "Text\n\n<<<\n\n" + "Words. " * 2000)
    assert "AnnA" in pages[1]
    assert pages[2].startswith("Title") or "Title" in pages[2]


def test_poems_in_an_article_start_pages_except_the_first():
    poem = "== {0}\n\n[verse]\n____\nline\n____\n\n"
    pages = adoc(ARTICLE + poem.format("A") + poem.format("B"))
    assert len(pages) == 2
    assert pages[0].startswith("TitleSubAnnAAline")


@pytest.mark.parametrize("header", [BOOK, ARTICLE])
def test_making_a_default_cover(header):
    pages = adoc(header + "Text", "--make-default-cover")
    assert pages[:2] == ["TitleSubAnnA", ""]


@pytest.mark.parametrize("tag", ["<body>", '<body data-type="book">'])
def test_the_body_can_have_attributes(tag):
    html = f"<html><head></head>{tag}\n<p>Text</p>\n</body></html>"
    assert _contents(html, "body") == "<p>Text</p>"


def test_table_cells_can_have_paragraphs():
    html = convert("|===\n|One\n\nTwo |B\n|===")
    assert re.search(r"<td><p>One</p><p>Two\s*</p></td>", html)


def test_a_book_is_marked_up_once():
    html = convert(BOOK + "[preface]\n== P\n\nText\n\n== One\n\n=== S\n\nMore")
    types = re.findall(r'<section [^>]*?data-type="(\w+)"', html)
    assert types == ["titlepage", "preface", "chapter", "sect1"]
    assert html.count('<p data-type="subtitle">') == 1


def test_an_article_has_one_title():
    html = convert(ARTICLE + "Text")
    assert html.count("<header>") == html.count("<h1>") == 1


@pytest.mark.parametrize("header", [BOOK, ARTICLE])
def test_authors_are_joined(header):
    html = convert(header.replace("Ann A", "Ann A; Bob B") + "Text")
    lines = re.findall(r'<p data-type="author">.*?</p>', html)
    assert lines == ['<p data-type="author">Ann A and Bob B</p>']


def test_running_heads_name_every_author():
    text = ARTICLE.replace("Ann A", "Ann A; Bob B") + "Words. " * 3000
    assert "AnnAandBobB" in adoc(text)[1]


def test_metadata():
    html = convert("= It's A & B\nAnn A; Bob B; Cy C\n:lang: en-GB\n\nText")
    assert '<html lang="en-GB">' in html
    assert "<title>It&#8217;s A &amp; B</title>" in html
    assert 'content="Ann A, Bob B and Cy C"' in html


def test_documents_without_a_title():
    assert "<header>" not in convert("Just text")
    assert "<header>" not in convert("= Title\n:notitle:\n\nText")


def test_includes(tmp_path):
    (tmp_path / "part.adoc").write_text("Included")
    source = tmp_path / "book.adoc"
    source.write_text("include::part.adoc[]")
    assert texts(run(source).stdout) == ["Included1"]
    data = source.read_bytes()
    document = read_source(data, SourceFormat.ASCIIDOC, tmp_path)
    assert [path.name for path in document.included_files] == ["part.adoc"]
    with pytest.raises(SourceError, match="missing.adoc"):
        convert("include::missing.adoc[]", tmp_path)


def test_a_missing_include_is_an_error_without_a_traceback(tmp_path):
    source = tmp_path / "book.adoc"
    source.write_text("Text\n\ninclude::missing.adoc[]")
    result = run(source, "-o", tmp_path / "book.pdf")
    assert result.returncode == 1
    assert b"Line 3" in result.stderr
    assert b"Traceback" not in result.stderr
    assert not (tmp_path / "book.pdf").exists()


def test_the_poem_is_the_same_in_every_format():
    def poem(suffix):
        path = POEM.with_suffix(suffix)
        format = SourceFormat.of(path)
        html = read_source(path.read_bytes(), format, path.parent).html
        return re.findall(r'<pre data-type="verse">(.*?)</pre>', html, re.S)

    assert "Dasher!" in "".join(poem(".adoc"))
    assert poem(".adoc") == poem(".md") == poem(".html")


@pytest.mark.parametrize("suffix", [".adoc", ".md"])
def test_the_examples_have_their_covers(suffix):
    pages = texts(run(POEM.with_suffix(suffix)).stdout)
    assert len(pages) == 15
    assert "publicdomain" in pages[1]
    assert pages[2] == "AVisitfromSt.NicholasClementC.Moore"
    assert pages[-2:] == ["", ""]
