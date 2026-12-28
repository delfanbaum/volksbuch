import json
import re
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager

import pytest

from volksbuch.paper import Paper
from volksbuch.preview import Preview
from volksbuch.source import SourceFormat

PAGE = "<section data-type='chapter'><h1>{0}</h1></section>"


@pytest.fixture
def files(tmp_path):
    source, css = tmp_path / "book.html", tmp_path / "book.css"
    source.write_text(PAGE.format("One"))
    css.write_text("")
    return source, css


def make_preview(source, css, paper=Paper.LETTER):
    format = SourceFormat.of(source)
    return Preview(source, format, [css], True, False, paper, source.parent)


@contextmanager
def events(source, css):
    """Run the preview, and yield its URL and the states it sends."""
    command = [sys.executable, "-c", "from volksbuch.cli import main; main()"]
    options = ["--css", css, "--port", "0", "--no-open"]
    process = subprocess.Popen(
        [*command, "preview", source, *options],
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        url = re.search(r"http://\S+", process.stderr.readline())[0]
        with urllib.request.urlopen(url + "events", timeout=20) as stream:
            yield (
                url,
                (
                    json.loads(line[6:])
                    for line in stream
                    if line.startswith(b"data: ")
                ),
            )
    finally:
        process.terminate()
        process.wait()
        process.stderr.close()


def test_saving_a_file_updates_the_browser(files):
    source, css = files
    with events(source, css) as (url, states):
        state = next(state for state in states if state["pages"])
        assert (state["pages"], state["messages"]) == (1, [])
        with urllib.request.urlopen(url + "pages/1") as response:
            before = response.read()
        assert before.startswith(b"\x89PNG")

        css.write_text("h1 { color: red }")
        assert next(states)["version"] > state["version"]
        with urllib.request.urlopen(url + "pages/1") as response:
            assert response.read() != before

        source.write_text(PAGE.format("One") + PAGE.format("Two"))
        assert next(states)["pages"] == 2


def test_errors_are_shown_and_the_last_good_pages_kept(files):
    source, css = files
    preview = make_preview(source, css)
    preview.update()
    source.write_text("")
    preview.update()
    assert preview.state()["pages"] == 1
    assert "empty" in preview.state()["messages"][0]
    source.unlink()
    preview.update()
    assert "book.html" in preview.state()["messages"][0]
    source.write_text(PAGE.format("Back"))
    preview.update()
    assert preview.state()["messages"] == []


def test_css_mistakes_are_shown(files):
    source, css = files
    css.write_text("p { colour: red }")
    preview = make_preview(source, css)
    preview.update()
    assert preview.state()["pages"] == 1
    assert "colour" in preview.state()["messages"][0]


def test_only_pages_that_exist_have_images(files):
    source, css = files
    preview = make_preview(source, css)
    assert preview.page_image(1) is None
    preview.update()
    assert preview.page_image(1)
    assert preview.page_image(0) is None
    assert preview.page_image(2) is None


def test_the_browser_is_told_the_shape_of_the_page(files):
    preview = make_preview(*files, Paper.LEGAL)
    preview.update()
    assert preview.state()["shape"] == pytest.approx(7 / 8.5)


def test_saving_an_included_file_updates_the_browser(files, tmp_path):
    source, included = tmp_path / "book.adoc", tmp_path / "part.adoc"
    source.write_text("include::part.adoc[]")
    included.write_text("One")
    with events(source, files[1]) as (_, states):
        assert next(state for state in states if state["pages"])["pages"] == 1
        time.sleep(1)  # for the preview to start watching the include
        included.write_text("One\n\n<<<\n\nTwo")
        state = next(states)
        assert (state["pages"], state["messages"]) == (2, [])
