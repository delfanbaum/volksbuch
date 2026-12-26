"""Read the kinds of document that Volksbuch accepts, as HTMLBook."""

import re
from dataclasses import dataclass, field
from enum import StrEnum
from html import escape
from pathlib import Path

import asciidocr

from volksbuch.markdown import convert_markdown


class SourceError(Exception):
    """A problem with the document, to report without a traceback."""


class SourceFormat(StrEnum):
    HTMLBOOK = "htmlbook"
    ASCIIDOC = "asciidoc"

    MARKDOWN = "markdown"

    @classmethod
    def of(cls, path: Path | None) -> "SourceFormat":
        """Guess a file's format from its name."""
        suffix = path.suffix.lower() if path else ""
        if suffix in {".adoc", ".asciidoc", ".asc"}:
            return cls.ASCIIDOC
        if suffix in {".md", ".markdown"}:
            return cls.MARKDOWN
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
    if format is SourceFormat.MARKDOWN:
        return _read_markdown(text)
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
    title = _contents(html, "title")
    return Source(
        _build(
            _contents(html, "body"),
            title=title,
            authors=[
                author["fullname"] for author in header.get("authors", [])
            ],
            language=attributes.get("lang"),
            is_book=document.doctype == "book",
            show_title="notitle" not in attributes,
        ),
        list(document.included_files),
    )


def _read_markdown(text: str) -> Source:
    try:
        document = convert_markdown(text)
    except ValueError as error:
        raise SourceError(str(error)) from error
    metadata = document.metadata
    doctype = str(metadata.get("doctype") or "article")
    if doctype not in {"article", "book"}:
        raise SourceError(f'The doctype is "{doctype}", not article or book.')

    authors = metadata.get("author") or []
    return Source(
        _build(
            document.body,
            title=document.title,
            subtitle=escape(str(metadata.get("subtitle") or ""), quote=False),
            authors=[
                str(author)
                for author in (
                    authors if isinstance(authors, list) else [authors]
                )
            ],
            language=metadata.get("lang"),
            is_book=doctype == "book",
        )
    )


def _build(
    body: str,
    *,
    title: str,
    subtitle: str = "",
    authors: list[str],
    language: str | None,
    is_book: bool,
    show_title: bool = True,
) -> str:
    """Make an HTMLBook document. The body and titles are already HTML.

    Without a subtitle, it is what follows the last colon and space in the
    title, as in Asciidoctor.
    """
    full_title = f"{title}: {subtitle}" if subtitle else title
    if not subtitle and ": " in title:
        title, _, subtitle = title.rpartition(": ")
    if is_book:
        body = _name_chapters(body)
    if title and show_title and 'data-type="titlepage"' not in body:
        body = _title(title, subtitle, authors, is_book) + body
    plain_title = re.sub(r"<[^>]*>", "", full_title)
    author = escape(_list_names(authors))
    return (
        f'<!DOCTYPE html>\n<html lang="{escape(str(language or "en"))}">\n'
        f'<head>\n<meta charset="utf-8"/>\n<title>{plain_title}</title>\n'
        + (f'<meta name="author" content="{author}"/>\n' if author else "")
        + f'</head>\n<body data-type="{"book" if is_book else "article"}">\n'
        f"{body}\n</body>\n</html>\n"
    )


def _title(title: str, subtitle: str, authors: list[str], is_book: bool) -> str:
    """Make a title page for a book, or a heading for an article."""
    lines = [f"<h1>{title}</h1>"]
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

    Until then they are numbered from the top: sect0 is a part, sect1 a chapter,
    and sect2 the first level of section inside a chapter.
    """
    if 'data-type="chapter"' in body:
        return body

    def name(match: re.Match) -> str:
        level = int(match[2])
        names = {0: "part", 1: "chapter"}
        return f"{match[1]}{names.get(level, f'sect{level - 1}')}"

    return re.sub(r'(<section [^>]*?data-type=")sect(\d)', name, body)


def _list_names(names: list[str]) -> str:
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _contents(html: str, tag: str) -> str:
    """Return what is inside an element that occurs once, like <body>."""
    match = re.search(rf"<{tag}\b[^>]*>(.*)</{tag}>", html, re.DOTALL)
    return match[1].strip() if match else ""
