import logging
import sys
from enum import StrEnum
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Annotated

import typer

from volksbuch.covers import CoverPage
from volksbuch.errors import VolksbuchError
from volksbuch.impose import (
    MOST_PAGES,
    PAGES_PER_SHEET,
    Flip,
    impose,
    sheet_count,
)
from volksbuch.paper import Paper
from volksbuch.preview import LOGGERS, serve
from volksbuch.render import Book, render
from volksbuch.source import SourceFormat, read_source

PREVIEW_HELP = "To preview a book as you edit it: volksbuch preview --help"


class Format(StrEnum):
    READING = "reading"
    PRINT = "print"


class Cover(StrEnum):
    INLINE = "inline"
    SEPARATE = "separate"
    NONE = "none"


FromOption = Annotated[
    SourceFormat | None,
    typer.Option(
        "--from",
        help="The document's format.  [default: asciidoc for .adoc, .asciidoc "
        "and .asc files, markdown for .md and .markdown; otherwise htmlbook]",
    ),
]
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
MakeCoverOption = Annotated[
    bool,
    typer.Option(
        "--make-default-cover",
        help="Make a front cover from the title and author, "
        "if the document doesn't have one.",
    ),
]
PaperOption = Annotated[
    Paper,
    typer.Option(
        "--size",
        case_sensitive=False,
        help="The paper to print on. A page is half a sheet.",
    ),
]
BaseDirOption = Annotated[
    Path | None,
    typer.Option(
        help="Where to find the document's images and includes.  "
        "[default: the file's directory, or the current one for stdin]",
        exists=True,
        file_okay=False,
    ),
]


def main() -> None:
    """Run `volksbuch [SOURCE]` or `volksbuch preview SOURCE`.

    The first is not a subcommand, so that piping needs no arguments. A file
    called "preview" can be given as ./preview.
    """
    app = typer.Typer(add_completion=False)
    args = sys.argv[1:]
    if args[:1] == ["preview"]:
        app.command()(preview)
        app(args[1:], prog_name="volksbuch preview")
    else:
        app.command(epilog=PREVIEW_HELP)(build)
        app(args, prog_name="volksbuch")


def _print_version(wanted: bool) -> None:
    if wanted:
        typer.echo(f"volksbuch {installed_version('volksbuch')}")
        raise typer.Exit()


def build(
    source: Annotated[
        Path | None,
        typer.Argument(
            help="HTMLBook, AsciiDoc or Markdown file.  [default: stdin]",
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
    cover: Annotated[
        Cover,
        typer.Option(
            help="inline: with the other pages. separate: in its own PDF, "
            "to print on different paper. none: left out.",
        ),
    ] = Cover.INLINE,
    source_format: FromOption = None,
    css: CssOption = None,
    default_css: DefaultCssOption = True,
    make_default_cover: MakeCoverOption = False,
    paper: PaperOption = Paper.LETTER,
    base_dir: BaseDirOption = None,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Show the version and exit.",
            callback=_print_version,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Turn an HTMLBook, AsciiDoc or Markdown document into a chapbook."""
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

    if make_default_cover and cover is Cover.NONE:
        _fail("--make-default-cover and --cover none contradict each other.")
    if cover is Cover.SEPARATE:
        if format is not Format.PRINT:
            _fail("--cover separate needs --format print.")
        if output is None:
            _fail("--cover separate makes two PDFs, so it needs --output.")

    if base_dir is None:
        base_dir = Path() if from_stdin else source.parent
    try:
        data = sys.stdin.buffer.read() if from_stdin else source.read_bytes()
        source_format = source_format or SourceFormat.of(source)
        document = read_source(data, source_format, base_dir)
        book = render(
            document.html,
            base_dir,
            css or [],
            default_css=default_css,
            make_cover=make_default_cover,
            paper=paper,
        )
        if cover is Cover.SEPARATE and not book.covers:
            _fail(
                'The document has no cover, such as class="front-cover". '
                "Add one, or use --make-default-cover."
            )
        if format is Format.PRINT:
            pdf = _impose_pages(book, flip, cover, paper)
        else:
            pdf = book.pdf(covers=cover is Cover.INLINE)
        if cover is Cover.SEPARATE:
            _write_cover(book, flip, output)
        if output is None:
            sys.stdout.buffer.write(pdf)
        else:
            output.write_bytes(pdf)
    except (VolksbuchError, OSError) as error:
        _fail(str(error))


def preview(
    source: Annotated[
        Path,
        typer.Argument(
            help="HTMLBook, AsciiDoc or Markdown file.",
            exists=True,
            dir_okay=False,
        ),
    ],
    source_format: FromOption = None,
    css: CssOption = None,
    default_css: DefaultCssOption = True,
    make_default_cover: MakeCoverOption = False,
    paper: PaperOption = Paper.LETTER,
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
            source_format or SourceFormat.of(source),
            css or [],
            default_css,
            make_default_cover,
            paper,
            base_dir or source.parent,
            port,
            open_browser,
        )
    except OSError as error:
        _fail(f"Can't use port {port}: {error.strerror}. Try --port 0.")


def _impose_pages(book: Book, flip: Flip, cover: Cover, paper: Paper) -> bytes:
    """Arrange a book for printing, and tell the user how to print it."""
    inline = cover is Cover.INLINE
    pages = book.page_count(covers=inline)

    ends_in_cover = inline and book.closing_pages > 0
    sheets = sheet_count(pages)
    total = sheets * PAGES_PER_SHEET
    where = "before the back cover" if ends_in_cover else "at the end"
    blanks = f", {total - pages} blank {where}" if total > pages else ""
    lines = [
        f"{total} pages{blanks}, on {sheets} sheet{'s' * (sheets != 1)} "
        f"of {paper.label}.",
        f"Print at actual size, two-sided, flipping on the {flip} edge.",
    ]
    if flip is Flip.LONG:
        lines.append(
            "Every second side is upside down on screen. That's intentional."
        )
    if cover is Cover.SEPARATE:
        total += PAGES_PER_SHEET
    if total > MOST_PAGES:
        lines.append(
            f"Warning: past {MOST_PAGES} pages, a stapled book gets hard to "
            "fold flat, and its inner pages stick out."
        )
    typer.echo("\n".join(lines), err=True)
    return book.print_pdf(flip, covers=inline)


def _write_cover(book: Book, flip: Flip, output: Path) -> None:
    """Write the cover's sheet next to the PDF of the other pages."""
    inside = {CoverPage.INSIDE_FRONT, CoverPage.INSIDE_BACK}
    one_sided = book.covers.isdisjoint(inside)
    path = output.with_stem(f"{output.stem}-cover")
    path.write_bytes(impose(book.cover_pdf(), flip, one_sided=one_sided))
    sides = "one side" if one_sided else "both sides"
    typer.echo(f"The cover is in {path}: 1 sheet, {sides}.", err=True)


def _log_warnings() -> None:
    """Show the libraries' warnings, such as missing images, on stderr."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    for name in LOGGERS:
        logging.getLogger(name).handlers = [handler]


def _fail(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)
