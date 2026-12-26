import io
import subprocess
import sys
from pathlib import Path

import pytest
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
    command = [sys.executable, "-c", "import volksbuch; volksbuch.main()"]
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
