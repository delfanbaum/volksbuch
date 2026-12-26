"""Convert Markdown to the contents of an HTMLBook document."""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from html import escape
from typing import Any

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.container import container_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin

COVERS = (
    "front-cover",
    "inside-front-cover",
    "inside-back-cover",
    "back-cover",
)

# Stands for a space at the start of a line of verse, which Markdown would drop
_INDENT = "\ue000"


@dataclass
class Markdown:
    """A converted document. Everything but `metadata` is HTML."""

    body: str
    title: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def convert_markdown(text: str) -> Markdown:
    """Convert a document. Raises ValueError if its front matter is wrong.

    The title is the front matter's, or else a level-one heading that starts the
    document, if there is no other of that level.
    """
    parser = _parser()
    env: dict[str, Any] = {}
    tokens = parser.parse(text, env)

    metadata = {}
    if tokens and tokens[0].type == "front_matter":
        metadata = _read_front_matter(tokens.pop(0).content)
    tokens, env["notes"] = _take_footnotes(tokens)

    title = ""
    if metadata.get("title"):
        title = parser.renderInline(str(metadata["title"]))
    elif (index := _find_title(tokens)) is not None:
        inline = tokens[index + 1]
        title = parser.renderer.render([inline], parser.options, env)
        del tokens[index : index + 3]
    _make_figures(tokens)
    return Markdown(_render_sections(parser, tokens, env), title, metadata)


def _parser() -> MarkdownIt:
    parser = MarkdownIt("commonmark", {"typographer": True})
    parser.enable(["table", "strikethrough", "smartquotes", "replacements"])
    parser.use(front_matter_plugin).use(footnote_plugin)
    for cover in COVERS:
        parser.use(container_plugin, cover, render=_render_cover)
    parser.add_render_rule("footnote_ref", _render_footnote)
    parser.add_render_rule("fence", _render_fence)
    return parser


def _read_front_matter(text: str) -> dict[str, Any]:
    try:
        metadata = yaml.safe_load(text) or {}
    except yaml.YAMLError as error:
        raise ValueError(f"The front matter is not valid: {error}") from error
    if not isinstance(metadata, dict):
        raise ValueError(
            "The front matter should be a list of names and values."
        )
    return metadata


def _is_section_heading(token: Token) -> bool:
    # Headings inside quotations, lists and covers don't start sections
    return token.type == "heading_open" and token.level == 0


def _find_title(tokens: list[Token]) -> int | None:
    """Find the heading that is the document's title. Covers can precede it."""
    headings = [
        i for i, token in enumerate(tokens) if _is_section_heading(token)
    ]
    if [tokens[i].tag for i in headings].count("h1") != 1:
        return None
    first = headings[0]
    before = [token for token in tokens[:first] if token.level == 0]
    if tokens[first].tag == "h1" and all(
        token.type.startswith("container_") for token in before
    ):
        return first
    return None


def _make_figures(tokens: list[Token]) -> None:
    """Make a figure of each image that is a paragraph of its own.

    Its caption is the image's title: ![alt](file.jpg "Caption").
    """
    for index, token in enumerate(tokens):
        children = token.children or []
        if [child.type for child in children] != ["image"]:
            continue
        start, end = tokens[index - 1], tokens[index + 1]
        if start.type != "paragraph_open":
            continue
        start.tag = end.tag = "figure"
        start.hidden = end.hidden = False
        caption = children[0].attrs.pop("title", None)
        if caption:
            text = Token("html_inline", "", 0)
            text.content = f"<figcaption>{escape(str(caption))}</figcaption>"
            children.append(text)


def _render_sections(
    parser: MarkdownIt, tokens: list[Token], env: dict[str, Any]
) -> str:
    """Render the document, with a <section> around each heading's contents.

    Sections nest one level at a time, however the headings are numbered.
    """
    html: list[str] = []
    open_levels: list[int] = []
    ids: set[str] = set()
    start = 0

    def flush(end: int) -> None:
        html.append(
            parser.renderer.render(tokens[start:end], parser.options, env)
        )

    for index, token in enumerate(tokens):
        if not _is_section_heading(token):
            continue
        flush(index)
        level = int(token.tag[1])
        while open_levels and open_levels[-1] >= level:
            open_levels.pop()
            html.append("</section>\n")
        open_levels.append(level)

        inline = tokens[index + 1]
        id = _make_id(inline.content, ids)
        title = parser.renderer.render([inline], parser.options, env)
        html.append(
            f'<section data-type="sect{len(open_levels)}" id="{id}">\n'
            f"<h1>{title}</h1>\n"
        )
        start = index + 3
    flush(len(tokens))
    html.append("</section>\n" * len(open_levels))
    return "".join(html)


def _make_id(heading: str, taken: set[str]) -> str:
    """Make an id as GitHub does, so that links to headings work."""
    base = re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")
    base = base or "section"
    id, number = base, 0
    while id in taken:
        number += 1
        id = f"{base}-{number}"
    taken.add(id)
    return id


def _take_footnotes(
    tokens: list[Token],
) -> tuple[list[Token], dict[int, list[Token]]]:
    """Remove the notes from the end, and return the text of each by its id."""
    notes: dict[int, list[Token]] = {}
    rest = []
    current = None
    in_notes = False
    for token in tokens:
        if token.type in {"footnote_block_open", "footnote_block_close"}:
            in_notes = token.type == "footnote_block_open"
        elif not in_notes:
            rest.append(token)
        elif token.type == "footnote_open":
            current = notes.setdefault(token.meta["id"], [])
        elif token.type == "inline" and current is not None:
            current.append(token)
    return rest, notes


def _render_footnote(
    renderer, tokens: Sequence[Token], index: int, options, env
) -> str:
    """Put a note where it is referred to, as HTMLBook does."""
    paragraphs = [
        renderer.render([token], options, env)
        for token in env.get("notes", {}).get(tokens[index].meta["id"], [])
    ]
    return f'<span data-type="footnote">{"<br/>".join(paragraphs)}</span>'


def _render_cover(
    renderer, tokens: Sequence[Token], index: int, options, env
) -> str:
    token = tokens[index]
    if token.nesting == 1:
        return f'<section class="{token.info.strip()}">\n'
    return "</section>\n"


def _render_fence(
    renderer, tokens: Sequence[Token], index: int, options, env
) -> str:
    """Render code, or a poem: ```verse, then who it's by, if anyone."""
    token = tokens[index]
    language, _, attribution = token.info.strip().partition(" ")
    if language != "verse":
        attribute = (
            f' data-code-language="{escape(language)}"' if language else ""
        )
        code = escape(token.content, quote=False)
        return f'<pre data-type="programlisting"{attribute}>{code}</pre>\n'

    text = re.sub(
        r"^[ \t]+",
        lambda match: _INDENT * len(match[0].expandtabs(4)),
        token.content.strip("\n"),
        flags=re.MULTILINE,
    )
    poem = _parser().renderInline(text).replace(_INDENT, " ")
    html = f'<pre data-type="verse">{poem}</pre>'
    if attribution.strip():
        by = _parser().renderInline(attribution.strip())
        html = (
            f'<blockquote>{html}<p data-type="attribution">{by}</p>'
            "</blockquote>"
        )
    return html + "\n"
