"""Read the kinds of document that Volksbuch accepts, as HTMLBook."""

import re
from dataclasses import dataclass, field
from enum import StrEnum
from html import escape
from pathlib import Path

import asciidocr


class SourceError(Exception):
    """A problem with the document, to report without a traceback."""


class SourceFormat(StrEnum):
    HTMLBOOK = "htmlbook"
    ASCIIDOC = "asciidoc"

    @classmethod
    def of(cls, path: Path | None) -> "SourceFormat":
        """Guess a file's format from its name."""
        if path and path.suffix.lower() in {".adoc", ".asciidoc", ".asc"}:
            return cls.ASCIIDOC
        return cls.HTMLBOOK


@dataclass
class Source:
    """A document as HTMLBook, and the other files that its text came from."""

    html: str
    included_files: list[Path] = field(default_factory=list)


def read_source(data: bytes, format: SourceFormat, base_dir: Path) -> Source:
    """Convert a document to HTMLBook. Its includes are found in `base_dir`."""
    if not data.strip():
        raise SourceError("The input is empty.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise SourceError(f"The input is not valid UTF-8: {error}") from error
    if format is SourceFormat.ASCIIDOC:
        return _read_asciidoc(text, base_dir)
    return Source(text)


def _read_asciidoc(text: str, base_dir: Path) -> Source:
    try:
        document = asciidocr.parse(text, base_dir=base_dir)
        html = document.to_html()
    except asciidocr.AsciidocrError as error:
        raise SourceError(str(error)) from error

    tree = document.to_dict()
    attributes = tree.get("attributes", {})
    header = tree.get("header", {})
    authors = [author["fullname"] for author in header.get("authors", [])]
    title = _between(html, "<title>", "</title>")
    body = _between(html, "<body>", "</body>")
    is_book = document.doctype == "book"
    if is_book:
        body = _name_chapters(body)
    if title and "notitle" not in attributes:
        body = _title(title, authors, is_book) + body

    language = escape(attributes.get("lang") or "en")
    author = escape(_list_names(authors))
    return Source(
        f'<!DOCTYPE html>\n<html lang="{language}">\n<head>\n'
        f'<meta charset="utf-8"/>\n<title>{title}</title>\n'
        + (f'<meta name="author" content="{author}"/>\n' if author else "")
        + f'</head>\n<body data-type="{document.doctype}">\n{body}\n'
        "</body>\n</html>\n",
        list(document.included_files),
    )


def _title(title: str, authors: list[str], is_book: bool) -> str:
    """A title page for a book, or a heading for an article.

    As in Asciidoctor, the subtitle is what follows the last colon and space.
    """
    main, _, subtitle = title.rpartition(": ")
    if not main:
        main, subtitle = title, ""
    lines = [f"<h1>{main}</h1>"]
    if subtitle:
        lines.append(f'<p data-type="subtitle">{subtitle}</p>')
    if authors:
        names = escape(_list_names(authors))
        lines.append(f'<p data-type="author">{names}</p>')
    contents = "\n".join(lines)
    if is_book:
        return f'<section data-type="titlepage">\n{contents}\n</section>\n'
    return f"<header>\n{contents}\n</header>\n"


def _name_chapters(body: str) -> str:
    """Name a book's sections as HTMLBook does.

    asciidocr numbers them all: sect0 is a part, sect1 a chapter, and sect2 the
    first level of section inside a chapter.
    """

    def name(match: re.Match) -> str:
        level = int(match[2])
        names = {0: "part", 1: "chapter"}
        return f"{match[1]}{names.get(level, f'sect{level - 1}')}"

    return re.sub(r'(<section [^>]*?data-type=")sect(\d)', name, body)


def _list_names(names: list[str]) -> str:
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _between(text: str, start: str, end: str) -> str:
    return text.partition(start)[2].rpartition(end)[0].strip()
