import io

import pypdfium2
import pytest
from pypdf import PdfReader
from test_cli import book, run, texts

FRONT = "<figure data-type='cover'>FRONT</figure>"
INSIDE_FRONT = "<div class='inside-front-cover'>INFRONT</div>"
INSIDE_BACK = "<div class='inside-back-cover'>INBACK</div>"
BACK = "<div class='back-cover other'>BACK</div>"
ALL = FRONT + INSIDE_FRONT + INSIDE_BACK + BACK


def body(pages: int) -> str:
    return "".join(
        f"<p style='break-before: page'>P{number}.</p>"
        for number in range(1, pages + 1)
    )


def halves(pdf: bytes) -> list[tuple[str, str]]:
    """Return the text on the left and right of each side of the sheets."""
    sides = []
    for page in pypdfium2.PdfDocument(pdf):
        text, middle = page.get_textpage(), page.get_width() / 2
        left = text.get_text_bounded(right=middle)
        right = text.get_text_bounded(left=middle)
        sides.append(tuple("".join(half.split()) for half in (left, right)))
    return sides


def test_reading_order_with_blank_insides():
    result = run(stdin=book(BACK + body(2) + FRONT))
    assert texts(result.stdout) == ["FRONT", "", "P1.1", "P2.2", "", "BACK"]


@pytest.mark.parametrize("name", ["class='front-cover'", "data-type='cover'"])
def test_covers_can_be_text_or_images(tmp_path, name):
    svg = "<svg xmlns='http://www.w3.org/2000/svg' width='900' height='1500'/>"
    (tmp_path / "tall.svg").write_text(svg)
    image = "<img src='tall.svg' alt=''/>"
    text = "<h1>Title</h1><p data-type='author'>Ann</p>"
    for front, back in [
        (f"<section {name}>{text}", f"<section class='back-cover'>{text}"),
        (f"<figure {name}>{image}", f"<figure class='back-cover'>{image}"),
    ]:
        tag = front[1:].split()[0]
        document = book(f"{front}</{tag}>{body(1)}{back}</{tag}>")
        result = run("--base-dir", tmp_path, stdin=document)
        assert result.stderr == b""
        cover = "TitleAnn" if tag == "section" else ""
        assert texts(result.stdout) == [cover, "", "P1.1", "", cover]


def test_the_insides_of_the_cover_can_be_filled():
    result = run(stdin=book(ALL + body(2)))
    pages = ["FRONT", "INFRONT", "P1.1", "P2.2", "INBACK", "BACK"]
    assert texts(result.stdout) == pages


def test_a_front_cover_does_not_need_a_back_cover():
    result = run(stdin=book(FRONT + body(1)))
    assert texts(result.stdout) == ["FRONT", "", "P1.1"]


def test_covers_are_found_inside_other_elements():
    section = f"<section data-type='chapter'><p>Text</p>{BACK}tail</section>"
    result = run(stdin=book(section))
    assert texts(result.stdout) == ["Texttail1", "", "BACK"]


def test_printing_inline_puts_blanks_before_the_back_cover():
    options = ["--format", "print", "--flip", "short"]
    result = run(*options, stdin=book(ALL + body(3)))
    assert halves(result.stdout) == [
        ("BACK", "FRONT"),
        ("INFRONT", "INBACK"),
        ("", "P1.1"),
        ("P2.2", "P3.3"),
    ]
    assert b"8 pages, 1 blank before the back cover" in result.stderr


@pytest.mark.parametrize("insides", [True, False])
def test_printing_the_cover_separately(tmp_path, insides):
    output = tmp_path / "out.pdf"
    options = ["--format", "print", "--flip", "short", "--cover", "separate"]
    document = book((ALL if insides else FRONT + BACK) + body(4))
    result = run(*options, "-o", output, stdin=document)
    assert result.returncode == 0
    assert halves(output.read_bytes()) == [("P4.4", "P1.1"), ("P2.2", "P3.3")]
    cover = (tmp_path / "out-cover.pdf").read_bytes()
    duplex = PdfReader(io.BytesIO(cover)).viewer_preferences.duplex
    if insides:
        assert halves(cover) == [("BACK", "FRONT"), ("INFRONT", "INBACK")]
        assert duplex == "/DuplexFlipShortEdge"
        assert b"both sides" in result.stderr
    else:
        assert halves(cover) == [("BACK", "FRONT")]
        assert duplex == "/Simplex"
        assert b"one side" in result.stderr


def test_a_separate_cover_counts_towards_the_length_warning(tmp_path):
    options = ["--format", "print", "--cover", "separate"]
    document = book(FRONT + body(40))
    result = run(*options, "-o", tmp_path / "out.pdf", stdin=document)
    assert b"Warning" in result.stderr


TITLE_PAGE = (
    "<section data-type='titlepage'><h1 id='t'>My <em>Book</em></h1>"
    "<p data-type='subtitle'>Sub</p>"
    "<p data-type='author'>Ann</p><p data-type='author'>Bob</p></section>"
)
AUTHOR = "<meta name='author' content='Meta Ann'/>"


@pytest.mark.parametrize(
    ("content", "head", "cover"),
    [
        (TITLE_PAGE, AUTHOR, "MyBookSubAnnBob"),
        ("<h1>Heading</h1>", AUTHOR, "HeadingMetaAnn"),
        ("<p>Text</p>", "", "Test"),
        (TITLE_PAGE + FRONT, "", "FRONT"),
    ],
)
def test_making_a_default_cover(content, head, cover):
    result = run("--make-default-cover", stdin=book(content, head))
    assert result.stderr == b""
    pages = texts(result.stdout)
    assert pages[:2] == [cover, ""]
    assert len(pages) == 3


def test_leaving_the_cover_out():
    result = run("--cover", "none", stdin=book(ALL + body(2)))
    assert texts(result.stdout) == ["P1.1", "P2.2"]


@pytest.mark.parametrize(
    ("options", "document", "message"),
    [
        ([], FRONT + FRONT, "more than one front cover"),
        ([], f"<div class='back-cover'>{body(2)}</div>", "takes up 2 pages"),
        (["--cover", "separate", "-o", "x.pdf"], FRONT, "--format print"),
        (["--cover", "separate", "--format", "print"], FRONT, "--output"),
        (
            ["--cover", "separate", "--format", "print", "-o", "x.pdf"],
            "<p>Text</p>",
            "no cover",
        ),
        (["--make-default-cover", "--cover", "none"], "<p>Text</p>", "none"),
    ],
)
def test_cover_mistakes_are_explained(tmp_path, options, document, message):
    result = run(*options, stdin=book(document), cwd=tmp_path)
    assert result.returncode == 1
    assert message in result.stderr.decode()
    assert "Traceback" not in result.stderr.decode()
    assert list(tmp_path.iterdir()) == []


def test_a_default_cover_needs_a_title():
    result = run("--make-default-cover", stdin=b"<p>Text</p>")
    assert result.returncode == 1
    assert b"no title" in result.stderr


def test_links_to_pages_still_work_behind_a_cover():
    link = "<a href='#there'>Go</a>"
    target = "<p id='there' style='break-before: page'>There</p>"
    pdf = run(stdin=book(FRONT + link + target)).stdout
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 4
    assert len(reader.pages[2]["/Annots"]) == 1
