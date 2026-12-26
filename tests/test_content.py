"""Images, lists, tables, code and other content in the default style."""

import io

import pypdf
import pypdfium2 as pdfium
import pytest
from test_cli import EXAMPLES, run, texts


def outside_the_margins(pdf, margin=0.5 * 72):
    """Find text that is too close to the sides of its page, or beyond them."""
    found = []
    for page in pdfium.PdfDocument(pdf):
        text = page.get_textpage()
        for index in range(text.count_chars()):
            char = text.get_text_range(index, 1)
            left, _, right, _ = text.get_charbox(index)
            if char.strip() and (
                left < margin or right > page.get_width() - margin
            ):
                found.append(char)
    return "".join(found)


@pytest.mark.parametrize("size", ["letter", "legal", "a4"])
@pytest.mark.parametrize("name", ["sampler.adoc", "sampler.md"])
def test_the_samplers_fit_on_the_page(name, size):
    result = run(EXAMPLES / name, "--size", size)
    assert result.stderr == b""
    assert outside_the_margins(result.stdout) == ""


@pytest.mark.parametrize(
    "html",
    [
        f"<pre>{'x' * 200}</pre>",
        f"<p>See <code>{'x' * 200}</code></p>",
        f"<p>See <a href='#'>https://example.com/{'x' * 200}</a></p>",
        f"<table><tr><td>A</td><td><code>{'x' * 200}</code></td></tr></table>",
    ],
    ids=["code", "inline code", "link", "table"],
)
def test_long_words_are_wrapped(html):
    pdf = run(stdin=f"<section>{html}</section>".encode()).stdout
    assert outside_the_margins(pdf) == ""
    assert "".join(texts(pdf)).count("x") >= 200


def test_notes_are_labeled():
    html = "<div data-type='{0}'><p>Text</p></div>"
    kinds = ["note", "tip", "important", "warning", "caution"]
    pdf = run(stdin="".join(map(html.format, kinds)).encode()).stdout
    text = "".join(texts(pdf)).lower()
    assert all(f"{kind}:text" in text for kind in kinds)


def test_long_tables_repeat_their_heading():
    rows = "<tr><td>Row</td></tr>" * 60
    html = f"<table><thead><tr><th>HEAD</th></tr></thead>{rows}</table>"
    pages = texts(run(stdin=html.encode()).stdout)
    assert len(pages) > 1
    assert all("HEAD" in page for page in pages)


@pytest.mark.parametrize(
    ("link", "printed"),
    [
        (
            "<a href='https://a.example/b?c=1'>Text</a>",
            "Text(https://a.example/b?c=1)",
        ),
        (
            "<a href='https://a.example/'>https://a.example</a>",
            "https://a.example",
        ),
        ("<a href='https://www.a.example'>a.example</a>", "a.example"),
        ("<a href='#here'>Text</a>", "Text"),
        ("<a href='mailto:a@a.example'>Text</a>", "Text"),
        ("<a>Text</a>", "Text"),
    ],
)
def test_links_print_their_address(link, printed):
    pdf = run(stdin=f"<p id='here'>{link}.</p>".encode()).stdout
    assert texts(pdf) == [f"{printed}.1"]


def test_a_link_over_two_lines_of_verse_prints_its_address_once():
    link = "<a href='https://a.example'>one\ntwo</a>"
    pdf = run(stdin=f"<pre data-type='verse'>{link}</pre>".encode()).stdout
    assert texts(pdf) == ["onetwo(https://a.example)1"]


def test_addresses_stay_out_of_running_heads():
    heading = "<h1><a href='https://a.example'>Title</a></h1>"
    html = (
        f"<section data-type='chapter'>{heading}{'<p>Text</p>' * 200}</section>"
    )
    pages = texts(run(stdin=html.encode()).stdout)
    assert "(https://a.example)" in pages[0]
    assert not any("a.example" in page for page in pages[1:])


def test_addresses_can_be_turned_off(tmp_path):
    css = tmp_path / "plain.css"
    css.write_text("a::after { content: none !important }")
    link = b"<p><a href='https://a.example'>Text</a></p>"
    assert texts(run("--css", css, stdin=link).stdout) == ["Text1"]


def test_code_uses_the_bundled_font():
    html = b"<p>Text</p><pre>Code <strong>bold</strong></pre>"
    page = pypdf.PdfReader(io.BytesIO(run(stdin=html).stdout)).pages[0]
    fonts = page["/Resources"]["/Font"].values()
    names = {font.get_object()["/BaseFont"].split("+")[-1] for font in fonts}
    assert {name.split("-")[0] for name in names} == {"EB", "Inconsolata"}
    assert len([name for name in names if "Inconsolata" in name]) == 2
