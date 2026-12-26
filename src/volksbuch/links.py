"""Mark links with their addresses, so that CSS can print them."""

from xml.etree.ElementTree import Element


def mark_links(root: Element) -> None:
    """Give each link to a website a data-address, for CSS to show after it.

    It is empty if the link's text is already the address.
    """
    for link in root.iter("a"):
        address = (link.get("href") or "").strip()
        text = "".join(link.itertext()).strip()
        # A linked image has no text to put an address after
        if text and address.lower().startswith(("http://", "https://")):
            is_shown = _simplify(text) == _simplify(address)
            link.set("data-address", "" if is_shown else address)


def _simplify(address: str) -> str:
    """Drop the parts that people leave out when they write an address."""
    address = address.lower().removeprefix("http://").removeprefix("https://")
    return address.removeprefix("www.").removesuffix("/")
