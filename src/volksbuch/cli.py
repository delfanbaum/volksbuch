import logging
import sys
from pathlib import Path
from typing import Annotated

import typer

from volksbuch.preview import serve
from volksbuch.render import RenderError, render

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
        output = output / f"{source.stem}.pdf"

    if base_dir is None:
        base_dir = Path() if from_stdin else source.parent
    try:
        data = sys.stdin.buffer.read() if from_stdin else source.read_bytes()
        pdf = render(data, base_dir, css or [], default_css)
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


def _log_warnings() -> None:
    """Show WeasyPrint's warnings, such as missing images, on stderr."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logging.getLogger("weasyprint").handlers = [handler]


def _fail(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)
