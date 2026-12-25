"""Pure helpers: parsing dates and rendering exhibits as Telegram HTML."""

from __future__ import annotations

from datetime import date, datetime
from html import escape

from .storage import Exhibit

CATEGORIES = {
    "Objects": "🏺",
    "Memories": "💭",
    "People": "👥",
    "Places": "🗺",
    "Achievements": "🏆",
    "Stories": "📖",
}

# Accepted input format -> how much of YYYY-MM-DD it actually tells us.
_DATE_FORMATS = {
    "%Y-%m-%d": 10,
    "%d/%m/%Y": 10,
    "%d %B %Y": 10,
    "%d %b %Y": 10,
    "%Y-%m": 7,
    "%m/%Y": 7,
    "%B %Y": 7,
    "%b %Y": 7,
    "%Y": 4,
}


def parse_date(text: str, today: date | None = None) -> str | None:
    """Normalise a date to YYYY, YYYY-MM or YYYY-MM-DD.

    Old memories rarely have an exact day, so partial dates are kept partial.
    Returns None for text that isn't a date, and for dates in the future.
    """
    today = today or date.today()
    text = " ".join(text.split())
    if text.lower() == "today":
        return today.isoformat()
    for pattern, precision in _DATE_FORMATS.items():
        try:
            parsed = datetime.strptime(text, pattern).date()
        except ValueError:
            continue
        return parsed.isoformat()[:precision] if parsed <= today else None
    return None


def pretty_date(value: str) -> str:
    parts = value.split("-")
    if len(parts) == 1:
        return value
    parsed = date(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) == 3 else 1)
    month = f"{parsed:%B} {parts[0]}"
    return f"{parsed.day} {month}" if len(parts) == 3 else month


def icon(category: str) -> str:
    return CATEGORIES.get(category, "🖼")


def placard(exhibit: Exhibit) -> str:
    """The museum label shown with an exhibit."""
    return (
        f"🏛 <b>EXHIBIT No. {exhibit.number:03d}</b>\n\n"
        f"<b>{escape(exhibit.title)}</b>\n"
        f"<i>{pretty_date(exhibit.date)}</i>\n\n"
        f"{escape(exhibit.description)}\n\n"
        f"{icon(exhibit.category)} {escape(exhibit.category)}"
    )


def listing_line(exhibit: Exhibit) -> str:
    return (
        f"{icon(exhibit.category)} <b>{escape(exhibit.title)}</b>, "
        f"{pretty_date(exhibit.date)}  /view_{exhibit.number}"
    )
