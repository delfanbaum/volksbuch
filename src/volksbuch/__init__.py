import sys

import typer

from volksbuch.cli import build, preview

PREVIEW_HELP = "To preview a book as you edit it: volksbuch preview --help"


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
