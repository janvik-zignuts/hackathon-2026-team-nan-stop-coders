"""What an email says. `utils` turns it into the one shared look."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Paragraph:
    text: str
    is_small: bool = False


@dataclass(frozen=True)
class Details:
    """The mint box: a label on the left and its value on the right."""

    rows: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Highlight:
    """The yellow box, for the one important thing of an email. Most emails have none."""

    title: str
    value: str
    note: str


@dataclass(frozen=True)
class Tips:
    """Short lines, each with a small icon."""

    lines: tuple[str, ...]


@dataclass(frozen=True)
class Button:
    label: str
    link: str


Block = Paragraph | Details | Highlight | Tips | Button


@dataclass(frozen=True)
class EmailContent:
    heading: str
    blocks: tuple[Block, ...]
    # Such as "Kind regards," and then the company. The second line is bold
    closing: tuple[str, ...] = ()
