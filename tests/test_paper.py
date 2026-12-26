from pathlib import Path

import pytest
from test_cli import EXAMPLES, book, run, sizes, texts

POEM = EXAMPLES / "a-visit-from-st-nicholas" / "a-visit-from-st-nicholas.html"
SVG = "<svg xmlns='http://www.w3.org/2000/svg' width='900' height='1500'/>"
MM = 72 / 25.4


@pytest.mark.parametrize(
    ("paper", "page", "sheet"),
    [
        ("letter", (396, 612), (792, 612)),
        ("legal", (504, 612), (1008, 612)),
        ("a4", (round(148.5 * MM), 595), (round(297 * MM), 595)),
        ("A4", (round(148.5 * MM), 595), (round(297 * MM), 595)),
    ],
)
def test_sizes(tmp_path, paper, page, sheet):
    document = book("<p>Text</p>")
    reading = run("--size", paper, stdin=document)
    assert sizes(reading.stdout) == {page}
    printed = run("--size", paper, "--format", "print", stdin=document)
    assert sizes(printed.stdout) == {sheet}


@pytest.mark.parametrize("paper", ["legal", "a4"])
def test_an_illustrated_book_fits_other_papers(paper):
    result = run(POEM, "--size", paper)
    assert result.stderr == b""
    pages = texts(result.stdout)
    assert "St.Nicholas" in pages[0]
    assert pages[1] == ""


@pytest.mark.parametrize("paper", ["letter", "legal", "a4"])
def test_a_tall_cover_image_fits_on_one_page(tmp_path: Path, paper):
    (tmp_path / "tall.svg").write_text(SVG)
    cover = "<figure class='front-cover'><img src='tall.svg'/></figure>"
    document = book(cover + "<p>Text</p>")
    result = run("--size", paper, "--base-dir", tmp_path, stdin=document)
    assert result.returncode == 0


def test_legal_has_the_same_page_breaks_as_letter():
    letter = run(POEM, "--size", "letter")
    legal = run(POEM, "--size", "legal")
    assert texts(letter.stdout) == texts(legal.stdout)


def test_user_css_wins_over_the_style_for_the_paper(tmp_path):
    css = tmp_path / "wide.css"
    rule = "margin-left: 2in; margin-right: 2in"
    css.write_text(f"@page :left {{ {rule} }} @page :right {{ {rule} }}")
    document = book("<p>" + "word " * 2000 + "</p>")
    usual = run("--size", "a4", stdin=document)
    narrow = run("--size", "a4", "--css", css, stdin=document)
    assert len(texts(narrow.stdout)) > 2 * len(texts(usual.stdout))
