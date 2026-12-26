from xml.etree import ElementTree

import pytest

from volksbuch.verse import mark_up_verse


def mark_up(poem: str) -> list[list[str]]:
    """Return the contents of each line, by stanza."""
    root = ElementTree.fromstring(
        f"<body><pre data-type='verse'>{poem}</pre></body>"
    )
    mark_up_verse(root)
    assert all(stanza.get("data-type") == "stanza" for stanza in root[0])
    return [[contents(line) for line in stanza] for stanza in root[0]]


def contents(line: ElementTree.Element) -> str:
    assert line.get("data-type") == "line"
    line.tail = None
    text = ElementTree.tostring(line, encoding="unicode")
    return text.removeprefix('<span data-type="line">').removesuffix("</span>")


@pytest.mark.parametrize(
    ("poem", "stanzas"),
    [
        ("one\ntwo\n\nthree", [["one", "two"], ["three"]]),
        ("\none\n", [["one"]]),
        ("one\n    two  gap", [["one", "    two  gap"]]),
        ("one\n \ntwo", [["one"], ["two"]]),
        ("one\n\n\ntwo", [["one"], ["\N{NO-BREAK SPACE}", "two"]]),
        ("one<br/>two<br/>\nthree", [["one", "two", "three"]]),
        ("a <em>b</em> c\nd", [["a <em>b</em> c", "d"]]),
        (
            "<em id='x' class='y'>a\n<b>b\n\nc</b></em> d",
            [
                ['<em id="x" class="y">a</em>', '<em class="y"><b>b</b></em>'],
                ['<em class="y"><b>c</b></em> d'],
            ],
        ),
        (
            "a<span data-type='footnote'>x\ny</span> b\nc",
            [['a<span data-type="footnote">x\ny</span> b', "c"]],
        ),
        ("", []),
    ],
)
def test_lines_and_stanzas(poem, stanzas):
    assert mark_up(poem) == stanzas


def test_other_preformatted_text_is_left_alone():
    source = '<body><pre data-type="programlisting">a\n\nb</pre></body>'
    root = ElementTree.fromstring(source)
    mark_up_verse(root)
    assert ElementTree.tostring(root, encoding="unicode") == source
