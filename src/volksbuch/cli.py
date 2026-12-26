import io
import logging
import sys
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from pypdf import PdfReader

from volksbuch.impose import (
    MOST_PAGES,
    PAGES_PER_SHEET,
    Flip,
    impose,
    sheet_count,
)
from volksbuch.preview import serve
from volksbuch.render import RenderError, render


class Format(StrEnum):
    READING = "reading"
    PRINT = "print"


CssOption = Annotated[
    list[Path] | None,
    typer.Option(
        help="CSS to apply over the default style. Can be repeated.",
        exists=True,
        dir_okay=False,
    ),
]
DefaultCssOption = Annotated[
    bool,
    typer.Option(
        "--default-css/--no-default-css",
        help="Start from the default style.",
    ),
]
BaseDirOption = Annotated[
    Path | None,
    typer.Option(
        help="Where to find the document's images.  "
        "[default: the file's directory, or the current one for stdin]",
        exists=True,
        file_okay=False,
    ),
]


def build(
    source: Annotated[
        Path | None,
        typer.Argument(
            help="HTMLBook file.  [default: stdin]",
            exists=True,
            dir_okay=False,
            allow_dash=True,
        ),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="PDF to write, or a directory to put it in.  "
            "[default: stdout]",
        ),
    ] = None,
    format: Annotated[
        Format,
        typer.Option(
            help="reading: pages in order. "
            "print: arranged to print, fold and staple.",
        ),
    ] = Format.READING,
    flip: Annotated[
        Flip,
        typer.Option(
            help="With --format print, the edge your printer flips on.",
        ),
    ] = Flip.LONG,
    css: CssOption = None,
    default_css: DefaultCssOption = True,
    base_dir: BaseDirOption = None,
) -> None:
    """Turn an HTMLBook document into a chapbook PDF."""
    _log_warnings()
    from_stdin = source is None or str(source) == "-"
    if from_stdin and sys.stdin.isatty():
        _fail("Nothing to read. Name a file, or pipe a document in.")
    if output is None and sys.stdout.isatty():
        _fail(
            "Not writing a PDF to the terminal. Use --output, or redirect it."
        )

    if output is not None and output.is_dir():
        if from_stdin:
            _fail(f"{output} is a directory. Name the PDF when piping.")
        suffix = "-print" if format is Format.PRINT else ""
        output = output / f"{source.stem}{suffix}.pdf"

    if base_dir is None:
        base_dir = Path() if from_stdin else source.parent
    try:
        data = sys.stdin.buffer.read() if from_stdin else source.read_bytes()
        pdf = render(data, base_dir, css or [], default_css)
        if format is Format.PRINT:
            pages = len(PdfReader(io.BytesIO(pdf)).pages)
            pdf = impose(pdf, flip)
            _explain_printing(pages, flip)
        if output is None:
            sys.stdout.buffer.write(pdf)
        else:
            output.write_bytes(pdf)
    except (RenderError, OSError) as error:
        _fail(str(error))


def preview(
    source: Annotated[
        Path,
        typer.Argument(help="HTMLBook file.", exists=True, dir_okay=False),
    ],
    css: CssOption = None,
    default_css: DefaultCssOption = True,
    base_dir: BaseDirOption = None,
    port: Annotated[
        int, typer.Option(help="Port to use; 0 picks a free one.")
    ] = 8765,
    open_browser: Annotated[
        bool, typer.Option("--open/--no-open", help="Open a browser.")
    ] = True,
) -> None:
    """Show the chapbook in a browser, updating it as you edit."""
    try:
        serve(
            source,
            css or [],
            default_css,
            base_dir or source.parent,
            port,
            open_browser,
        )
    except OSError as error:
        _fail(f"Can't use port {port}: {error.strerror}. Try --port 0.")


def _explain_printing(pages: int, flip: Flip) -> None:
    sheets = sheet_count(pages)
    total = sheets * PAGES_PER_SHEET
    blanks = f", {total - pages} blank at the end" if total > pages else ""
    lines = [
        f"{total} pages{blanks}, on {sheets} sheet{'s' * (sheets != 1)}.",
        f"Print at actual size, two-sided, flipping on the {flip} edge.",
    ]
    if flip is Flip.LONG:
        lines.append(
            "Every second side is upside down on screen. That's intentional."
        )
    if total > MOST_PAGES:
        lines.append(
            f"Warning: past {MOST_PAGES} pages, a stapled book gets hard to "
            "fold flat, and its inner pages stick out."
        )
    typer.echo("\n".join(lines), err=True)


def _log_warnings() -> None:
    """Show WeasyPrint's warnings, such as missing images, on stderr."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logging.getLogger("weasyprint").handlers = [handler]


def _fail(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)
