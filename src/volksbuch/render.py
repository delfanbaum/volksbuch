"""Lay out HTMLBook as the pages of a chapbook."""

import os
import sys
from collections.abc import Sequence
from functools import cache
from pathlib import Path

from volksbuch.covers import CoverPage, make_front_cover, take_covers
from volksbuch.errors import VolksbuchError
from volksbuch.impose import Flip, impose
from volksbuch.links import mark_links
from volksbuch.paper import Paper
from volksbuch.verse import mark_up_verse

PANGO_HELP = """\
WeasyPrint could not load Pango, the text layout library it needs.

  macOS:          brew install pango
  Debian/Ubuntu:  apt install libpango-1.0-0 libpangoft2-1.0-0
  Other systems:  https://doc.courtbouillon.org/weasyprint/stable/first_steps.html"""


class RenderError(VolksbuchError):
    """A problem with laying out the document."""


class Book:
    """The laid-out pages of a book, with its covers kept apart.

    The covers are not counted in the page numbers.
    """

    def __init__(self, body, covers: dict[CoverPage, object], blank):
        self._body = body
        self._covers = covers
        self._blank = blank

    @property
    def covers(self) -> set[CoverPage]:
        """The covers that the document has."""
        return set(self._covers)

    @property
    def closing_pages(self) -> int:
        """How many pages of `pdf()` must stay at the very end of the book."""
        return len(self._pair(CoverPage.INSIDE_BACK, CoverPage.BACK))

    def page_count(self, covers: bool = True) -> int:
        """How many pages `pdf()` has."""
        opening = self._pair(CoverPage.FRONT, CoverPage.INSIDE_FRONT)
        cover_pages = len(opening) + self.closing_pages if covers else 0
        return len(self._body.pages) + cover_pages

    def pdf(self, covers: bool = True) -> bytes:
        """Return the pages in reading order.

        A cover's other side is included too, and is blank unless the document
        has something for it.
        """
        pages = list(self._body.pages)
        if covers:
            pages = [
                *self._pair(CoverPage.FRONT, CoverPage.INSIDE_FRONT),
                *pages,
                *self._pair(CoverPage.INSIDE_BACK, CoverPage.BACK),
            ]
        return self._body.copy(pages).write_pdf()

    def print_pdf(self, flip: Flip = Flip.LONG, covers: bool = True) -> bytes:
        """Return the pages arranged to print two-sided, fold and staple.

        `flip` is the edge that the printer flips on. Any blank pages needed to
        fill the last sheet go before the back cover.
        """
        closing = self.closing_pages if covers else 0
        return impose(self.pdf(covers), flip, closing)

    def cover_pdf(self) -> bytes:
        """Return the four pages of the cover alone, in reading order."""
        pages = [self._cover(cover) for cover in CoverPage]
        return self._body.copy(pages).write_pdf()

    def _pair(self, *sides: CoverPage) -> list:
        if self.covers.isdisjoint(sides):
            return []
        return [self._cover(side) for side in sides]

    def _cover(self, cover: CoverPage):
        return self._covers.get(cover, self._blank)


def render(
    html: str,
    base_dir: Path,
    stylesheets: Sequence[Path] = (),
    *,
    default_css: bool = True,
    make_cover: bool = False,
    paper: Paper = Paper.LETTER,
) -> Book:
    """Lay out an HTMLBook document.

    Relative URLs in the document are resolved from `base_dir`. `stylesheets`
    are applied in order, after the default style unless `default_css` is false.
    `make_cover` makes a front cover if the document doesn't have one. A page is
    half a sheet of `paper`.
    """
    weasyprint = _load_weasyprint()
    from weasyprint.text.fonts import FontConfiguration

    # Shared, or fonts loaded by @font-face are not found
    fonts = FontConfiguration()
    css = [
        weasyprint.CSS(filename=path, font_config=fonts)
        for path in (*paper.default_styles * default_css, *stylesheets)
    ]
    # Last, so that the page always fits the paper
    page_size = weasyprint.CSS(
        string=f"@page {{ size: {paper.page_size} !important }}"
    )
    css.append(page_size)

    base_url = base_dir.resolve().as_uri() + "/"

    def lay_out(document):
        mark_links(document.etree_element)
        mark_up_verse(document.etree_element)
        return document.render(stylesheets=css, font_config=fonts)

    document = weasyprint.HTML(string=html, base_url=base_url)
    try:
        elements = take_covers(document.etree_element)
    except ValueError as error:
        raise RenderError(str(error)) from error
    if make_cover and CoverPage.FRONT not in elements:
        front = make_front_cover(document.etree_element)
        if front is None:
            raise RenderError("The document has no title to put on a cover.")
        elements[CoverPage.FRONT] = front

    covers = {}
    for cover, element in elements.items():
        # The same document, for its styles, with only the cover in it
        alone = weasyprint.HTML(string=html, base_url=base_url)
        body = alone.etree_element.find("body")
        body.text = None
        body[:] = [element]
        pages = lay_out(alone).pages
        if len(pages) != 1:
            raise RenderError(
                f"The {cover} takes up {len(pages)} pages, but must fit on one."
            )
        covers[cover] = pages[0]

    blank = weasyprint.HTML(string="<p>").render(stylesheets=[page_size])
    return Book(lay_out(document), covers, blank.pages[0])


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
