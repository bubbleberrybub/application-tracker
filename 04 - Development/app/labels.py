"""Display labels and formatting for templates.

The database stores English codes (e.g. 'interview'). This module turns
them into German text for the interface. Other languages come later.
"""

from datetime import datetime

from flask import has_request_context

from .db import get_settings

STATUS_LABELS = {
    "draft": "Entwurf",
    "submitted": "Versendet",
    "in_review": "In Bearbeitung",
    "interview": "Vorstellungsgespräch",
    "offer": "Angebot",
    "accepted": "Angenommen",
    "rejected": "Absage",
    "withdrawn": "Zurückgezogen",
}

# Statuses that mean "still in progress".
ACTIVE_STATUSES = ("submitted", "in_review", "interview", "offer")

APPLICATION_TYPE_LABELS = {
    "job": "Stelle",
    "apprenticeship": "Ausbildung",
    "internship": "Praktikum",
    "working_student": "Werkstudent",
    "other": "Sonstiges",
}

EVENT_TYPE_LABELS = {
    "interview": "Vorstellungsgespräch",
    "phone_call": "Telefonat",
    "video_call": "Videocall",
    "meeting": "Treffen",
    "assessment": "Assessment",
    "deadline": "Frist",
    "follow_up": "Nachfassen",
    "other": "Sonstiges",
}


CHANNEL_LABELS = {
    "email": "E-Mail",
    "phone": "Telefon",
    "meeting": "Treffen",
    "video_call": "Videocall",
    "letter": "Brief",
    "portal": "Bewerbungsportal",
    "other": "Sonstiges",
}

DIRECTION_LABELS = {
    "outgoing": "Ausgehend",
    "incoming": "Eingehend",
}


# Choices for the settings page. Key = value stored in the settings table,
# value = strftime pattern for Python.
DATE_FORMATS = {
    "DD.MM.YYYY": "%d.%m.%Y",
    "YYYY-MM-DD": "%Y-%m-%d",
    "MM/DD/YYYY": "%m/%d/%Y",
}
TIME_FORMATS = ("24h", "12h")


def _user_formats():
    """(date pattern, time format) from the settings, with safe defaults."""
    if not has_request_context():
        return "%d.%m.%Y", "24h"
    settings = get_settings()
    return (DATE_FORMATS.get(settings.get("date_format"), "%d.%m.%Y"),
            settings.get("time_format", "24h"))


def _clock(dt, time_format):
    """10:00 or 10:00 AM. Built by hand: strftime's %p depends on the
    computer's language and can come out empty on a German Windows."""
    if time_format == "12h":
        hour = dt.hour % 12 or 12
        return f"{hour}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
    return dt.strftime("%H:%M")


def _parse(value):
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


def format_datetime(value, with_time=True):
    """'2026-12-15 10:00:00' -> '15.12.2026 10:00' (depends on the settings)."""
    dt = _parse(value)
    if dt is None:
        return value or ""
    date_pattern, time_format = _user_formats()
    text = dt.strftime(date_pattern)
    return f"{text} {_clock(dt, time_format)}" if with_time else text


def format_time(value):
    """'2026-12-15 14:30:00' -> '14:30' or '2:30 PM'."""
    dt = _parse(value)
    if dt is None:
        return ""
    return _clock(dt, _user_formats()[1])


def init_app(app):
    """Make the labels available in templates as filters."""
    app.jinja_env.filters["status_label"] = lambda c: STATUS_LABELS.get(c, c)
    app.jinja_env.filters["type_label"] = lambda c: APPLICATION_TYPE_LABELS.get(c, c)
    app.jinja_env.filters["event_label"] = lambda c: EVENT_TYPE_LABELS.get(c, c)
    app.jinja_env.filters["channel_label"] = lambda c: CHANNEL_LABELS.get(c, c)
    app.jinja_env.filters["direction_label"] = lambda c: DIRECTION_LABELS.get(c, c)
    app.jinja_env.filters["datetime"] = format_datetime
    app.jinja_env.filters["time"] = format_time
    app.jinja_env.filters["date"] = lambda v: format_datetime(v, with_time=False)

    # The label dictionaries, e.g. for <select> lists in forms.
    app.context_processor(lambda: {
        "STATUS_LABELS": STATUS_LABELS,
        "APPLICATION_TYPE_LABELS": APPLICATION_TYPE_LABELS,
        "CHANNEL_LABELS": CHANNEL_LABELS,
        "EVENT_TYPE_LABELS": EVENT_TYPE_LABELS,
        "DIRECTION_LABELS": DIRECTION_LABELS,
    })
