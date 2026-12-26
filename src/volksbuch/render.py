"""Render HTMLBook to a reading PDF: one chapbook page per PDF page."""

import os
import sys
from functools import cache
from importlib import resources
from pathlib import Path

# The folded size of a US Letter sheet
PAGE_WIDTH = "5.5in"
PAGE_HEIGHT = "8.5in"

PANGO_HELP = """\
WeasyPrint could not load Pango, the text layout library it needs.

  macOS:          brew install pango
  Debian/Ubuntu:  apt install libpango-1.0-0 libpangoft2-1.0-0
  Other systems:  https://doc.courtbouillon.org/weasyprint/stable/first_steps.html"""


DEFAULT_CSS = resources.files("volksbuch") / "styles" / "default.css"


class RenderError(Exception):
    """A problem to report to the user without a traceback."""


def render(source: bytes, base_dir: Path, stylesheets: list[Path]) -> bytes:
    """Return a PDF of an HTMLBook document.

    Relative URLs in the document are resolved from `base_dir`. `stylesheets`
    are applied in order, after the default style.
    """
    if not source.strip():
        raise RenderError("The input is empty.")
    try:
        html = source.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise RenderError(f"The input is not valid UTF-8: {error}") from error

    weasyprint = _load_weasyprint()
    css = [weasyprint.CSS(string=DEFAULT_CSS.read_text(encoding="utf-8"))]
    for path in stylesheets:
        css.append(weasyprint.CSS(filename=path))
    # Last, so that the page always fits the paper
    css.append(
        weasyprint.CSS(
            string=f"@page {{ size: {PAGE_WIDTH} {PAGE_HEIGHT} !important }}"
        )
    )

    base_url = base_dir.resolve().as_uri() + "/"
    return weasyprint.HTML(string=html, base_url=base_url).write_pdf(
        stylesheets=css
    )


@cache
def _load_weasyprint():
    """Import WeasyPrint, helping it to find Homebrew's libraries on macOS."""
    if sys.platform == "darwin":
        # Python only searches Homebrew's directories if this names them
        name = "DYLD_FALLBACK_LIBRARY_PATH"
        paths = [os.environ[name]] if os.environ.get(name) else []
        paths += ["/opt/homebrew/lib", "/usr/local/lib", "/usr/lib"]
        os.environ[name] = ":".join(paths)
    try:
        import weasyprint
    except OSError as error:
        raise RenderError(PANGO_HELP) from error
    return weasyprint
