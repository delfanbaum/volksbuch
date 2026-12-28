import io
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib.tables._g_l_y_f import Glyph
from pypdf import PdfReader

EXAMPLES = Path(__file__).parent.parent / "examples"
EXAMPLE = EXAMPLES / "a-scandal-in-bohemia.html"
HALF_LETTER = (396, 612)  # 5.5 x 8.5 in, in points


def book(body: str, head: str = "") -> bytes:
    return (
        f"<!DOCTYPE html><html lang='en'><head><title>Test</title>{head}</head>"
        f"<body data-type='book'>{body}</body></html>"
    ).encode()


def run(*args, stdin: bytes = b"", cwd=None) -> subprocess.CompletedProcess:
    command = [sys.executable, "-c", "from volksbuch.cli import main; main()"]
    return subprocess.run(
        [*command, *map(str, args)],
        input=stdin,
        capture_output=True,
        cwd=cwd,
        check=False,
    )


def read(pdf: bytes) -> PdfReader:
    return PdfReader(io.BytesIO(pdf))


def texts(pdf: bytes) -> list[str]:
    """Each page's text, without spaces: pypdf sees some kerning as a space."""
    return ["".join(page.extract_text().split()) for page in read(pdf).pages]


def sizes(pdf: bytes) -> set[tuple[int, int]]:
    boxes = [page.mediabox for page in read(pdf).pages]
    return {(round(box.width), round(box.height)) for box in boxes}


def test_version():
    result = run("--version")
    assert result.returncode == 0
    assert result.stdout.decode().strip() == f"volksbuch {version('volksbuch')}"
    assert result.stderr == b""


def test_pipes_the_example_book():
    result = run(stdin=EXAMPLE.read_bytes())
    assert result.returncode == 0
    assert result.stderr == b""
    assert sizes(result.stdout) == {HALF_LETTER}
    pages = texts(result.stdout)
    assert "ArthurConanDoyle" in pages[0]
    assert "ToSherlockHolmes" in pages[2]
    assert "honourabletitle" in pages[-1]


def test_file_and_stdin_give_the_same_pages(tmp_path):
    output = tmp_path / "book.pdf"
    result = run(EXAMPLE, "-o", output)
    assert result.returncode == 0
    assert result.stdout == b""
    piped = run(stdin=EXAMPLE.read_bytes()).stdout
    assert texts(output.read_bytes()) == texts(piped)


def test_output_can_be_a_directory(tmp_path):
    result = run(EXAMPLE, "-o", tmp_path)
    assert result.returncode == 0
    assert sizes((tmp_path / f"{EXAMPLE.stem}.pdf").read_bytes()) == {
        HALF_LETTER
    }


def test_piped_input_needs_a_file_name_not_a_directory(tmp_path):
    result = run("-o", tmp_path, stdin=book("<p>Text</p>"))
    assert result.returncode == 1
    assert b"is a directory" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_a_dash_means_stdin():
    result = run("-", stdin=book("<p>Text</p>"))
    assert texts(result.stdout) == ["Text1"]


def test_chapters_start_new_pages():
    chapter = "<section data-type='chapter'><h1>{0}</h1><p>Text</p></section>"
    pdf = run(stdin=book(chapter.format("One") + chapter.format("Two"))).stdout
    assert texts(pdf) == ["OneText1", "TwoText2"]


def test_user_css_is_layered_in_order_over_the_default(tmp_path):
    first, second = tmp_path / "first.css", tmp_path / "second.css"
    first.write_text('@page { @bottom-center { content: "FIRST" } }')
    second.write_text('@page { @bottom-center { content: "SECOND" } }')
    document = book("<p>Text</p>")
    result = run("--css", first, stdin=document)
    assert texts(result.stdout) == ["TextFIRST"]
    result = run("--css", first, "--css", second, stdin=document)
    assert texts(result.stdout) == ["TextSECOND"]


def test_running_heads_skip_the_first_page_of_each_chapter():
    title = "<h1>Book</h1><p data-type='author'>Ann</p>"
    text = "<p>Text</p><div style='break-before: page'>More</div>"
    chapter = "<section data-type='chapter'><h1>{0}</h1>" + text * 2
    pdf = run(
        stdin=book(
            f"<section data-type='titlepage'>{title}</section>"
            f"{chapter.format('One')}</section>"
            f"{chapter.format('Two')}</section>"
        )
    ).stdout
    pages = texts(pdf)
    assert len(pages) == 7
    assert pages[0] == "BookAnn"
    assert "Ann" not in pages[1] and pages[1].endswith("2")
    assert "One" in pages[2]
    assert "Ann" in pages[3]
    assert pages[4].count("Two") == 1
    assert "Ann" in pages[5]
    assert "Two" in pages[6]


def test_the_default_style_uses_its_own_fonts_and_can_be_turned_off():
    def fonts(*options):
        result = run(*options, stdin=book("<p>Text</p>"))
        assert result.stderr == b""
        assert sizes(result.stdout) == {HALF_LETTER}
        resources = read(result.stdout).pages[0]["/Resources"]
        values = resources["/Font"].values()
        return [font.get_object()["/BaseFont"] for font in values]

    assert all("EB-Garamond" in name for name in fonts())
    assert not any("EB-Garamond" in name for name in fonts("--no-default-css"))


def test_a_poem_keeps_its_lines_with_or_without_the_default_style():
    poem = book("<pre data-type='verse'>one\ntwo\n\nthree</pre>")
    for options in [], ["--no-default-css"]:
        page = read(run(*options, stdin=poem).stdout).pages[0].extract_text()
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        assert lines[:3] == ["one", "two", "three"]


def test_each_poem_starts_a_page_unless_overridden(tmp_path):
    def section(title, content):
        return f"<section data-type='sect1'><h1>{title}</h1>{content}</section>"

    verse = "<pre data-type='verse'>line</pre>"
    document = book(
        section("A", verse)
        + section("B", f"<blockquote>{verse}<p>By</p></blockquote>")
        + section("C", "<p>Prose</p>")
        + section("D", "<p>More prose</p>")
    )
    assert len(texts(run(stdin=document).stdout)) == 2
    css = tmp_path / "flow.css"
    css.write_text('[data-type="sect1"] { break-before: auto }')
    assert len(texts(run("--css", css, stdin=document).stdout)) == 1


def test_a_stanza_moves_to_the_next_page_unless_it_is_very_long():
    def pages(lines):
        verse = "\n".join(f"L{number}." for number in range(lines))
        space = "<div style='height: 5in'></div>"
        poem = f"{space}<pre data-type='verse'>{verse}</pre>"
        return texts(run(stdin=book(poem)).stdout)

    assert "L0." not in pages(14)[0]
    assert "L0.L1." in pages(40)[0]


def test_css_can_load_a_font_file(tmp_path):
    font = FontBuilder(1000)
    font.setupGlyphOrder([".notdef", "x"])
    font.setupCharacterMap({ord("x"): "x"})
    font.setupGlyf({name: Glyph() for name in (".notdef", "x")})
    font.setupHorizontalMetrics({".notdef": (500, 0), "x": (500, 0)})
    font.setupHorizontalHeader(ascent=800, descent=-200)
    font.setupNameTable({"familyName": "Handmade", "styleName": "Regular"})
    font.setupOS2()
    font.setupPost()
    font.save(tmp_path / "handmade.ttf")
    css = tmp_path / "font.css"
    css.write_text(
        "@font-face { font-family: Mine; src: url(handmade.ttf) }"
        "p { font-family: Mine }"
    )
    result = run("--css", css, stdin=book("<p>x</p>"))
    fonts = read(result.stdout).pages[0]["/Resources"]["/Font"].values()
    assert any("Mine" in font.get_object()["/BaseFont"] for font in fonts)


@pytest.mark.parametrize("where", ["document", "stylesheet"])
def test_css_cannot_change_the_page_size(tmp_path, where):
    rule = "@page { size: A3 } @page :first { size: A3 }"
    if where == "document":
        result = run(stdin=book("<p>Text</p>", f"<style>{rule}</style>"))
    else:
        css = tmp_path / "size.css"
        css.write_text(rule)
        result = run("--css", css, stdin=book("<p>Text</p>"))
    assert sizes(result.stdout) == {HALF_LETTER}


def test_images_are_found_from_the_right_directory(tmp_path):
    svg = "<svg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/>"
    (tmp_path / "dot.svg").write_text(svg)
    document = book("<p><img src='dot.svg' alt=''/>Text</p>")
    source = tmp_path / "book.html"
    source.write_bytes(document)
    assert run(source).stderr == b""
    assert run(stdin=document, cwd=tmp_path).stderr == b""
    assert run("--base-dir", tmp_path, stdin=document).stderr == b""


def test_missing_images_warn_without_spoiling_the_pdf():
    result = run(stdin=book("<p><img src='nope.png'/>Text</p>"))
    assert result.returncode == 0
    assert b"nope.png" in result.stderr
    assert len(read(result.stdout).pages) == 1


def test_text_without_a_declared_charset_is_utf8():
    pdf = run(stdin=book("<p>“Café”</p>")).stdout
    assert "“Café”" in texts(pdf)[0]


@pytest.mark.parametrize(
    ("stdin", "message"),
    [(b" \n", b"empty"), (b"<p>caf\xe9</p>", b"UTF-8")],
)
def test_bad_input_is_an_error_without_a_traceback(stdin, message):
    result = run(stdin=stdin)
    assert result.returncode == 1
    assert message in result.stderr
    assert b"Traceback" not in result.stderr
    assert result.stdout == b""


def test_unwritable_output_is_an_error_without_a_traceback(tmp_path):
    result = run("-o", tmp_path / "no" / "book.pdf", stdin=book("<p>Text</p>"))
    assert result.returncode == 1
    assert b"Traceback" not in result.stderr


def test_print_format(tmp_path):
    result = run(EXAMPLE, "--format", "print", "-o", tmp_path)
    assert result.returncode == 0
    pdf = (tmp_path / f"{EXAMPLE.stem}-print.pdf").read_bytes()
    assert sizes(pdf) == {(792, 612)}
    assert len(read(pdf).pages) == 14
    assert b"28 pages, on 7 sheets of US Letter" in result.stderr
    assert b"long edge" in result.stderr
    assert b"upside down" in result.stderr
    assert b"Warning" not in result.stderr


@pytest.mark.parametrize(("pages", "warns"), [(40, False), (41, True)])
def test_long_print_books_warn_but_still_work(pages, warns):
    body = "<p style='break-after: page'>Text</p>" * (pages - 1) + "<p>End</p>"
    options = ["--format", "print", "--flip", "short"]
    result = run(*options, stdin=book(body))
    assert result.returncode == 0
    assert len(read(result.stdout).pages) == (22 if warns else 20)
    assert (b"Warning" in result.stderr) == warns
    assert (b"3 blank at the end" in result.stderr) == warns
    assert b"short edge" in result.stderr
    assert b"upside down" not in result.stderr
