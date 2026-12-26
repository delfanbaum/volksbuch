"""Mark up the lines and stanzas of poems, so that CSS can style them.

Poems follow asciidocr's convention: <pre data-type="verse">, with a line of
text for each line of verse and a blank line between stanzas.
"""

from copy import deepcopy
from xml.etree.ElementTree import Element


def mark_up_verse(root: Element) -> None:
    """Wrap each line of verse, and each stanza, in a <span data-type>.

    Line breaks and spaces are kept, so a poem still reads correctly without a
    stylesheet.
    """
    for poem in root.iter("pre"):
        if poem.get("data-type") == "verse":
            stanzas = _stanzas(_Lines(poem).lines)
            poem.text = None
            poem[:] = stanzas


class _Lines:
    """Split an element's contents into lines.

    An inline element that runs over several lines is repeated in each.
    """

    def __init__(self, poem: Element):
        self.lines = [_span("line")]
        # The inline elements we are inside, as copied into the current line
        self._open: list[Element] = []
        self._add_contents(poem)

    def _add_contents(self, element: Element) -> None:
        self._add_text(element.text)
        for child in element:
            if child.tag == "br":
                self._start_line()
                # "<br/>" at the end of a line is one line break, not two
                self._add_text((child.tail or "").removeprefix("\n"))
                continue
            if child.get("data-type") == "footnote":
                note = deepcopy(child)
                note.tail = None
                self._parent.append(note)
            elif isinstance(child.tag, str):
                copy = Element(child.tag, child.attrib)
                self._parent.append(copy)
                self._open.append(copy)
                self._add_contents(child)
                self._open.pop()
            self._add_text(child.tail)

    @property
    def _parent(self) -> Element:
        return self._open[-1] if self._open else self.lines[-1]

    def _add_text(self, text: str | None) -> None:
        first, *rest = (text or "").split("\n")
        _append_text(self._parent, first)
        for line in rest:
            self._start_line()
            _append_text(self._parent, line)

    def _start_line(self) -> None:
        self.lines.append(_span("line"))
        parent = self.lines[-1]
        for index, element in enumerate(self._open):
            attributes = {k: v for k, v in element.items() if k != "id"}
            copy = Element(element.tag, attributes)
            # Show a link's address once, after its last line
            element.attrib.pop("data-address", None)
            parent.append(copy)
            self._open[index] = parent = copy


def _stanzas(lines: list[Element]) -> list[Element]:
    stanzas: list[Element] = []
    blanks = 0
    for line in lines:
        if _is_blank(line):
            blanks += 1
            continue
        if blanks or not stanzas:
            if stanzas:
                stanzas[-1][-1].tail = None
                stanzas[-1].tail = "\n\n"
            stanza = _span("stanza")
            # Keep any extra space that the poet left between stanzas
            for _ in range(blanks - 1 if stanzas else 0):
                space = _span("line")
                space.text = "\N{NO-BREAK SPACE}"
                space.tail = "\n"
                stanza.append(space)
            stanzas.append(stanza)
        blanks = 0
        line.tail = "\n"
        stanzas[-1].append(line)
    if stanzas:
        stanzas[-1][-1].tail = None
    return stanzas


def _is_blank(line: Element) -> bool:
    return not "".join(line.itertext()).strip() and line.find(".//img") is None


def _span(data_type: str) -> Element:
    return Element("span", {"data-type": data_type})


def _append_text(parent: Element, text: str) -> None:
    if len(parent):
        parent[-1].tail = (parent[-1].tail or "") + text
    else:
        parent.text = (parent.text or "") + text
