"""Display labels and formatting for templates.

The database stores English codes (e.g. 'interview'). This module turns
them into German text for the interface. Other languages come later.
"""

from datetime import datetime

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


def format_datetime(value, with_time=True):
    """'2026-12-15 10:00:00' -> '15.12.2026 10:00'."""
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return value
    return dt.strftime("%d.%m.%Y %H:%M" if with_time else "%d.%m.%Y")


def init_app(app):
    """Make the labels available in templates as filters."""
    app.jinja_env.filters["status_label"] = lambda c: STATUS_LABELS.get(c, c)
    app.jinja_env.filters["type_label"] = lambda c: APPLICATION_TYPE_LABELS.get(c, c)
    app.jinja_env.filters["event_label"] = lambda c: EVENT_TYPE_LABELS.get(c, c)
    app.jinja_env.filters["channel_label"] = lambda c: CHANNEL_LABELS.get(c, c)
    app.jinja_env.filters["direction_label"] = lambda c: DIRECTION_LABELS.get(c, c)
    app.jinja_env.filters["datetime"] = format_datetime
    # '2026-12-15 10:00:00' -> '10:00'
    app.jinja_env.filters["time"] = lambda v: v[11:16] if v else ""
    app.jinja_env.filters["date"] = lambda v: format_datetime(v, with_time=False)

    # The label dictionaries, e.g. for <select> lists in forms.
    app.context_processor(lambda: {
        "STATUS_LABELS": STATUS_LABELS,
        "APPLICATION_TYPE_LABELS": APPLICATION_TYPE_LABELS,
        "CHANNEL_LABELS": CHANNEL_LABELS,
        "EVENT_TYPE_LABELS": EVENT_TYPE_LABELS,
        "DIRECTION_LABELS": DIRECTION_LABELS,
    })
