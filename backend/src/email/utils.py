"""Turns the content of an email into HTML and plain text. Every email has this look."""

import re
from html import escape

from src.email.constants import (
    BUTTON_HTML,
    CLOSING_HTML,
    DEFAULT_ICON,
    DETAIL_ROW_HTML,
    DETAILS_HTML,
    DOCUMENT_HTML,
    HIGHLIGHT_HTML,
    ICONS,
    LINK_HTML,
    PARAGRAPH_HTML,
    PREVIEW_LENGTH,
    SMALL_PARAGRAPH_HTML,
    TIP_HTML,
    TIPS_HTML,
)
from src.email.schemas import (
    Block,
    Button,
    Details,
    EmailContent,
    Highlight,
    Paragraph,
    Tips,
)

_GREETING = re.compile(
    r"(?:hello|hi|hey|dear)\b[^,.!?:\n]{0,40}(?=[,!]?$)", re.IGNORECASE
)
_DETAIL = re.compile(r"([^\W\d_][^:/]{0,23}): +(\S.{0,99})")
_LINK = re.compile(r"https?://\S+")
_LINK_END = ".,;:!?)]}>\"'"
# Kept on one line, so a phone never splits "10:30 AM"
_CLOCK_TIME = re.compile(r"(?<=\d) (?=[AP]M\b)")
_BULLET = "- "
_CLOSING_MAX_LINES = 4
_CLOSING_MAX_LENGTH = 40


def render_html(content: EmailContent) -> str:
    # Escaped everywhere, because people type names, messages and more
    return DOCUMENT_HTML.substitute(
        heading=escape(content.heading),
        preview=escape(_preview(content)),
        blocks="".join(_block_html(block) for block in content.blocks),
        closing=_closing_html(content.closing),
    )


def render_text(content: EmailContent) -> str:
    """The same email for apps that show no HTML."""
    parts = [content.heading, *(_block_text(block) for block in content.blocks)]
    if content.closing:
        parts.append("\n".join(content.closing))
    return "\n\n".join(parts)


def read_message(
    body: str, *, heading: str, link: str | None, buttons: dict[str, str]
) -> EmailContent:
    """Find the parts of a plain text message, which a person may have edited.

    Only what the text says is shown, so a box never differs from it. `buttons` maps the
    line above an address to the label of its button. The button of `link` is always shown.
    """
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body.strip())]
    paragraphs = [part for part in paragraphs if part]

    first, _, rest = paragraphs[0].partition("\n") if paragraphs else ("", "", "")
    if greeting := _GREETING.match(first.strip()):
        heading = f"{greeting.group().strip()}, {heading}"
        paragraphs[:1] = [rest.strip()] if rest.strip() else []
    else:
        heading = heading[:1].upper() + heading[1:]

    closing: tuple[str, ...] = ()
    # The address can come after the closing, when it was added to an edited text
    for index in range(len(paragraphs) - 1, -1, -1):
        if link is not None and link in paragraphs[index]:
            continue
        if _is_closing(paragraphs[index]):
            closing = tuple(_lines(paragraphs.pop(index)))
        break

    blocks: list[Block] = []
    for paragraph in paragraphs:
        blocks += _read_paragraph(paragraph, link, buttons)
    if link is not None and not any(
        isinstance(block, Button) and block.link == link for block in blocks
    ):
        blocks.append(Button(label=buttons[""], link=link))
    return EmailContent(heading=heading, blocks=tuple(blocks), closing=closing)


def _read_paragraph(
    paragraph: str, link: str | None, buttons: dict[str, str]
) -> list[Block]:
    lines = _lines(paragraph)
    *before, last = lines
    if _LINK.fullmatch(last):
        lead = "\n".join(before)
        label = buttons.get(lead) if lead else None
        if label is not None:
            return [Button(label=label, link=last)]
        if last == link:
            button = Button(label=buttons[""], link=last)
            return [Paragraph(lead), button] if lead else [button]
    if all(line.startswith(_BULLET) for line in lines):
        return [Tips(tuple(line.removeprefix(_BULLET).strip() for line in lines))]
    rows = [_DETAIL.fullmatch(line) for line in lines]
    # One such line can be a normal sentence, such as "Please note: ..."
    if len(rows) > 1 and all(rows):
        return [Details(tuple((row[1], row[2]) for row in rows if row))]
    return [Paragraph("\n".join(lines))]


def _lines(paragraph: str) -> list[str]:
    return [line.strip() for line in paragraph.split("\n")]


def _is_closing(paragraph: str) -> bool:
    lines = _lines(paragraph)
    return (
        1 < len(lines) <= _CLOSING_MAX_LINES
        and lines[0].endswith(",")
        and len(lines[0]) <= _CLOSING_MAX_LENGTH
    )


def _preview(content: EmailContent) -> str:
    """The line that an inbox shows next to the subject."""
    for block in content.blocks:
        if isinstance(block, Paragraph):
            text = " ".join(block.text.split())
            if len(text) <= PREVIEW_LENGTH:
                return text
            return text[:PREVIEW_LENGTH].rsplit(" ", 1)[0] + "…"
    return ""


def _block_html(block: Block) -> str:
    match block:
        case Paragraph(text, is_small):
            html = SMALL_PARAGRAPH_HTML if is_small else PARAGRAPH_HTML
            return html.format(text=_text_html(text))
        case Details(rows):
            return DETAILS_HTML.format(
                rows="".join(
                    DETAIL_ROW_HTML.format(
                        label=escape(label),
                        value=_CLOCK_TIME.sub("&nbsp;", escape(value)),
                    )
                    for label, value in rows
                )
            )
        case Highlight(title, value, note):
            return HIGHLIGHT_HTML.format(
                title=escape(title), value=escape(value), note=escape(note)
            )
        case Tips(lines):
            return TIPS_HTML.format(
                rows="".join(
                    TIP_HTML.format(icon=_icon(line), text=_text_html(line))
                    for line in lines
                )
            )
        case Button(label, link):
            return BUTTON_HTML.format(label=escape(label), link=escape(link))


def _block_text(block: Block) -> str:
    match block:
        case Paragraph(text):
            return text
        case Details(rows):
            return "\n".join(f"{label}: {value}" for label, value in rows)
        case Highlight(title, value, note):
            return f"{title}: {value}\n{note}"
        case Tips(lines):
            return "\n".join(f"{_BULLET}{line}" for line in lines)
        case Button(label, link):
            return f"{label}:\n{link}"


def _text_html(text: str) -> str:
    """Escape a text, keep its lines, and make web addresses work as links."""
    parts = []
    end = 0
    for found in _LINK.finditer(text):
        link = found.group().rstrip(_LINK_END)
        parts += [
            escape(text[end : found.start()]),
            LINK_HTML.format(link=escape(link)),
        ]
        end = found.start() + len(link)
    parts.append(escape(text[end:]))
    return "".join(parts).replace("\n", "<br>\n")


def _icon(line: str) -> str:
    words = set(re.findall(r"[a-z]+", line.lower()))
    return next((icon for icon, about in ICONS if words & about), DEFAULT_ICON)


def _closing_html(lines: tuple[str, ...]) -> str:
    if not lines:
        return ""
    first, *others = [escape(line) for line in lines]
    if others:
        others[0] = f"<strong>{others[0]}</strong>"
    return CLOSING_HTML.format(text="<br>\n".join([first, *others]))
