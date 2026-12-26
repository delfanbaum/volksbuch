"""Arrange the pages of a reading PDF for saddle-stitching.

Each sheet of paper holds four pages, two on each side. Printed on both sides,
stacked, folded and stapled at the fold, the pages read in order.
"""

import io
from enum import StrEnum

from pypdf import PdfReader, PdfWriter, Transformation

PAGES_PER_SHEET = 4

# Creep, the inner pages sticking out past the outer ones, shows beyond this
MOST_PAGES = 40


class Flip(StrEnum):
    """The edge that the printer turns the paper over on."""

    LONG = "long"
    SHORT = "short"


def sheet_count(pages: int) -> int:
    return -(-pages // PAGES_PER_SHEET)


def page_order(pages: int) -> list[tuple[int, int]]:
    """Return the left and right page of each side: front, back, front, ...

    Pages count from 1. Those past the last page are blanks.
    """
    total = sheet_count(pages) * PAGES_PER_SHEET
    sides = []
    for first in range(1, total // 2, 2):
        last = total + 1 - first
        sides.append((last, first))
        sides.append((first + 1, last - 1))
    return sides


def impose(pdf: bytes, flip: Flip) -> bytes:
    """Return a PDF with a page for each side of each sheet.

    A printer that flips on the long edge turns a landscape sheet's back upside
    down, so for those the backs are upside down here.
    """
    reader = PdfReader(io.BytesIO(pdf))
    pages = reader.pages
    width, height = pages[0].mediabox.width, pages[0].mediabox.height

    writer = PdfWriter()
    for index, side in enumerate(page_order(len(pages))):
        sheet = writer.add_blank_page(2 * width, height)
        is_back = index % 2 == 1
        for number, x in zip(side, (0, width), strict=True):
            if number > len(pages):
                continue
            place = Transformation().translate(x, 0)
            if is_back and flip is Flip.LONG:
                place = place.rotate(180).translate(2 * width, height)
            sheet.merge_transformed_page(pages[number - 1], place)
        sheet.compress_content_streams()

    if reader.metadata:
        writer.add_metadata(reader.metadata)
    # Hints for print dialogs, which not all of them follow
    preferences = writer.create_viewer_preferences()
    preferences.print_scaling = "/None"
    preferences.duplex = (
        "/DuplexFlipLongEdge" if flip is Flip.LONG else "/DuplexFlipShortEdge"
    )

    # Merging leaves behind unused copies of each page's contents
    writer.compress_identical_objects(remove_orphans=True)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()
