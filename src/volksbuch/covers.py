"""Separate a document's covers from the rest of it.

Each side of the cover has a class, and can hold anything: text, images or both.
HTMLBook's data-type="cover" works for the front too.
"""

from collections.abc import Callable
from copy import deepcopy
from enum import StrEnum
from xml.etree.ElementTree import Element


class CoverPage(StrEnum):
    FRONT = "front cover"
    INSIDE_FRONT = "inside front cover"
    INSIDE_BACK = "inside back cover"
    BACK = "back cover"


def _has_class(name: str) -> Callable[[Element], bool]:
    return lambda element: name in element.get("class", "").split()


_IS_COVER: dict[CoverPage, Callable[[Element], bool]] = {
    CoverPage.FRONT: lambda element: (
        element.get("data-type") == "cover"
        or _has_class("front-cover")(element)
    ),
    CoverPage.INSIDE_FRONT: _has_class("inside-front-cover"),
    CoverPage.INSIDE_BACK: _has_class("inside-back-cover"),
    CoverPage.BACK: _has_class("back-cover"),
}


def take_covers(root: Element) -> dict[CoverPage, Element]:
    """Remove the covers from a document, and return them.

    Raises ValueError if there is more than one of any of them.
    """
    covers: dict[CoverPage, Element] = {}
    for parent in list(root.iter()):
        for element in list(parent):
            for cover, matches in _IS_COVER.items():
                if matches(element):
                    if cover in covers:
                        raise ValueError(f"There is more than one {cover}.")
                    covers[cover] = element
                    _remove(parent, element)
                    break
    return covers


def make_front_cover(root: Element) -> Element | None:
    """Make a front cover from a document's title, subtitle and author.

    These come from its title page, or else its metadata. Returns None if it has
    no title.
    """
    title_page = _first(root, _is_title)
    body = root.find("body")
    title = subtitle = None
    authors: list[Element] = []
    if title_page is not None:
        title = title_page.find(".//h1")
        subtitle = title_page.find(".//*[@data-type='subtitle']")
        authors = title_page.findall(".//*[@data-type='author']")
    if title is None and body is not None:
        title = body.find("h1")
    if title is None:
        title = root.find("head/title")
    if title is None or not "".join(title.itertext()).strip():
        return None
    if not authors:
        for meta in root.iterfind("head/meta[@name='author']"):
            author = Element("p")
            author.text = meta.get("content")
            authors.append(author)

    cover = Element("section", {"class": "front-cover"})
    cover.append(_copy(title, "h1"))
    if subtitle is not None:
        cover.append(_copy(subtitle, "p", "subtitle"))
    cover.extend(_copy(author, "p", "author") for author in authors)
    return cover


def _is_title(element: Element) -> bool:
    """Whether this is a title page, or the heading of an article."""
    return element.get("data-type") == "titlepage" or element.tag == "header"


def _copy(element: Element, tag: str, data_type: str | None = None) -> Element:
    """Copy an element's contents into a new one, leaving out any ids."""
    copy = Element(tag, {"data-type": data_type} if data_type else {})
    copy.text = element.text
    copy.extend(deepcopy(child) for child in element)
    for child in copy.iter():
        child.attrib.pop("id", None)
    return copy


def _first(root: Element, matches: Callable[[Element], bool]) -> Element | None:
    return next((e for e in root.iter() if matches(e)), None)


def _remove(parent: Element, element: Element) -> None:
    """Remove an element, but not the text after it."""
    index = list(parent).index(element)
    if element.tail:
        if index:
            before = parent[index - 1]
            before.tail = (before.tail or "") + element.tail
        else:
            parent.text = (parent.text or "") + element.tail
        element.tail = None
    del parent[index]
