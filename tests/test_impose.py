import io

import pypdfium2
import pytest
from PIL import ImageChops, ImageStat
from pypdf import PdfReader

from volksbuch.impose import Flip, impose, page_order, sheet_count
from volksbuch.render import render


def make_book(tmp_path, pages: int) -> bytes:
    body = "".join(
        f"<h1 style='break-before: page'>{number}</h1><p>Page {number}</p>"
        for number in range(1, pages + 1)
    )
    return render(f"<title>Test</title>{body}".encode(), tmp_path, []).pdf()


def images(pdf: bytes) -> list:
    pages = pypdfium2.PdfDocument(pdf)
    return [page.render(scale=1).to_pil().convert("L") for page in pages]


def same(one, two) -> bool:
    difference = ImageStat.Stat(ImageChops.difference(one, two)).mean[0]
    return one.size == two.size and difference < 0.05


def fold(sides: list, flip: Flip) -> list:
    """Print, stack and fold the sides, and return the pages in book order."""
    fronts, backs = sides[::2], sides[1::2]
    if flip is Flip.LONG:
        # The paper turns over top to bottom, so its back arrives inverted
        backs = [back.rotate(180) for back in backs]
    width, height = fronts[0].size
    left = (0, 0, width // 2, height)
    right = (width // 2, 0, width, height)
    first_half, second_half = [], []
    for front, back in zip(fronts, backs, strict=True):
        first_half += [front.crop(right), back.crop(left)]
        second_half += [front.crop(left), back.crop(right)]
    return first_half + second_half[::-1]


def test_page_order():
    assert page_order(8) == [(8, 1), (2, 7), (6, 3), (4, 5)]
    assert page_order(1) == [(None, 1), (None, None)]
    assert page_order(6) == [(None, 1), (2, None), (6, 3), (4, 5)]


def test_blanks_go_before_the_closing_pages():
    assert page_order(6, closing=1) == [(6, 1), (2, None), (None, 3), (4, 5)]
    assert page_order(6, closing=2) == [(6, 1), (2, 5), (None, 3), (4, None)]
    assert page_order(8, closing=2) == page_order(8)


@pytest.mark.parametrize(
    ("pages", "sheets"), [(1, 1), (4, 1), (5, 2), (28, 7), (29, 8)]
)
def test_sheet_count(pages, sheets):
    assert sheet_count(pages) == sheets
    assert len(page_order(pages)) == 2 * sheets


@pytest.mark.parametrize("flip", Flip)
@pytest.mark.parametrize("count", [1, 4, 6, 12])
def test_folded_sheets_read_like_the_original(tmp_path, count, flip):
    reading = make_book(tmp_path, count)
    pages = images(reading)
    assert len(pages) == count
    folded = fold(images(impose(reading, flip)), flip)
    assert len(folded) % 4 == 0 and len(folded) - count < 4
    for page, original in zip(folded, pages, strict=False):
        assert same(page, original)
    for blank in folded[count:]:
        assert blank.getextrema() == (255, 255)
    if count > 1:
        assert not same(folded[0], pages[1])


def test_the_wrong_flip_is_noticed(tmp_path):
    reading = make_book(tmp_path, 4)
    folded = fold(images(impose(reading, Flip.LONG)), Flip.SHORT)
    assert same(folded[0], images(reading)[0])
    assert not same(folded[1], images(reading)[1])


def test_the_print_pdf_is_not_bloated(tmp_path):
    text = "<p>Some words to fill the page with.</p>" * 400
    reading = render(text.encode(), tmp_path, []).pdf()
    assert len(impose(reading, Flip.LONG)) < 1.5 * len(reading)


def test_sheets_are_landscape_letter_with_hints_for_printing(tmp_path):
    reader = PdfReader(io.BytesIO(impose(make_book(tmp_path, 4), Flip.LONG)))
    for page in reader.pages:
        assert (page.mediabox.width, page.mediabox.height) == (792, 612)
        assert page.rotation == 0
    assert reader.metadata.title == "Test"
    assert reader.viewer_preferences.duplex == "/DuplexFlipLongEdge"
    assert reader.viewer_preferences.print_scaling == "/None"
