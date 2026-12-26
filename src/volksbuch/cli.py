import logging
import sys
from pathlib import Path
from typing import Annotated

import typer

from volksbuch.render import RenderError, render


def cli(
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
    css: Annotated[
        list[Path] | None,
        typer.Option(
            help="CSS to apply over the default style. Can be repeated.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    base_dir: Annotated[
        Path | None,
        typer.Option(
            help="Where to find the document's images.  "
            "[default: the file's directory, or the current one for stdin]",
            exists=True,
            file_okay=False,
        ),
    ] = None,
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
        output = output / f"{source.stem}.pdf"

    if base_dir is None:
        base_dir = Path() if from_stdin else source.parent
    try:
        data = sys.stdin.buffer.read() if from_stdin else source.read_bytes()
        pdf = render(data, base_dir, css or [])
        if output is None:
            sys.stdout.buffer.write(pdf)
        else:
            output.write_bytes(pdf)
    except (RenderError, OSError) as error:
        _fail(str(error))


def _log_warnings() -> None:
    """Show WeasyPrint's warnings, such as missing images, on stderr."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logging.getLogger("weasyprint").handlers = [handler]


def _fail(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)
