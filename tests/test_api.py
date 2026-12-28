"""Volksbuch as a library, using only its public names."""

import subprocess
import sys
from pathlib import Path

import pytest
from test_covers import ALL, BACK, FRONT, body, halves

import volksbuch
from volksbuch import Flip, Paper, SourceFormat


def test_a_document_can_be_made_into_a_book():
    text = b"---\ntitle: Small\nauthor: Ann\n---\n\nSome text."
    source = volksbuch.read_source(text, SourceFormat.MARKDOWN, Path())
    book = volksbuch.render(
        source.html, Path(), make_cover=True, paper=Paper.A4
    )
    assert book.covers == {volksbuch.CoverPage.FRONT}
    assert book.pdf().startswith(b"%PDF")
    sides = halves(book.print_pdf())
    assert len(sides) == 2
    assert sides[0] == ("", "SmallAnn")


def test_print_pdf_puts_blanks_before_the_back_cover():
    book = volksbuch.render(ALL + body(3), Path())
    assert halves(book.print_pdf(Flip.SHORT)) == [
        ("BACK", "FRONT"),
        ("INFRONT", "INBACK"),
        ("", "P1.1"),
        ("P2.2", "P3.3"),
    ]


def test_print_pdf_can_leave_out_the_covers():
    book = volksbuch.render(FRONT + body(3) + BACK, Path())
    assert halves(book.print_pdf(Flip.SHORT, covers=False)) == [
        ("", "P1.1"),
        ("P2.2", "P3.3"),
    ]


def test_errors_share_a_base():
    with pytest.raises(volksbuch.VolksbuchError, match="empty"):
        volksbuch.read_source(b"", SourceFormat.MARKDOWN, Path())
    with pytest.raises(volksbuch.VolksbuchError, match="more than one"):
        volksbuch.render(FRONT + FRONT, Path())


def test_importing_does_not_load_the_cli():
    code = "import sys, volksbuch; sys.exit('typer' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
