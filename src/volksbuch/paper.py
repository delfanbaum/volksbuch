"""The paper sizes that chapbooks are printed on."""

from enum import StrEnum
from pathlib import Path

STYLES = Path(__file__).parent / "styles"


class Paper(StrEnum):
    LETTER = "letter"
    LEGAL = "legal"
    A4 = "a4"

    @property
    def label(self) -> str:
        return {"letter": "US Letter", "legal": "US Legal", "a4": "A4"}[self]

    @property
    def page_size(self) -> str:
        """The CSS size of a page: half a sheet, folded across its long side."""
        return {
            "letter": "5.5in 8.5in",
            "legal": "7in 8.5in",
            # A hair wider than A5, which is rounded down to 148mm
            "a4": "148.5mm 210mm",
        }[self]

    @property
    def default_styles(self) -> list[Path]:
        """The default style, and any changes to it for this size."""
        styles = [STYLES / "default.css"]
        if self is not Paper.LETTER:
            styles.append(STYLES / f"{self}.css")
        return styles
