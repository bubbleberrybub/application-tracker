"""Kalender: month view, events and reminders.

The file is called events.py, not calendar.py, so it is not confused with
Python's built-in "calendar" module, which is used below.
"""

import calendar as pycal
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, url_for)

from .db import get_db, get_setting
from .i18n import N_, _
from .labels import EVENT_TYPE_LABELS

bp = Blueprint("calendar", __name__, url_prefix="/calendar")

# Written out by hand: month names from the system locale would depend on
# the language Windows is set to.
# N_() marks them for translation; they are translated when shown.
MONTH_NAMES = [N_("Januar"), N_("Februar"), N_("März"), N_("April"), N_("Mai"),
               N_("Juni"), N_("Juli"), N_("August"), N_("September"),
               N_("Oktober"), N_("November"), N_("Dezember")]
WEEKDAYS = [N_("Mo"), N_("Di"), N_("Mi"), N_("Do"), N_("Fr"), N_("Sa"), N_("So")]

# Reminder choices: minutes before the start -> label.
REMINDER_PRESETS = {
    15: N_("15 Minuten vorher"),
    60: N_("1 Stunde vorher"),
    1440: N_("1 Tag vorher"),
    10080: N_("1 Woche vorher"),
}

DB_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_EVENTS_PER_DAY = 3


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _int_or_none(value):
    """'12' -> 12, '' or anything else -> None."""
    value = (value or "").strip()
    return int(value) if value.isdigit() else None


def get_event(event_id):
    """One event with the names of everything it is linked to."""
    row = get_db().execute(
        """
        SELECT e.*, c.name AS company_name, a.position_title,
               TRIM(COALESCE(p.first_name, '') || ' ' || p.last_name) AS contact_name
        FROM events e
        LEFT JOIN companies c ON c.company_id = e.company_id
        LEFT JOIN applications a ON a.application_id = e.application_id
        LEFT JOIN contacts p ON p.contact_id = e.contact_id
        WHERE e.event_id = ?
        """,
        (event_id,),
    ).fetchone()
    if row is None:
        abort(404)
    return row


def form_choices():
    """Companies, applications and contacts for the <select> lists."""
    db = get_db()
    return {
        "companies": db.execute(
            "SELECT company_id, name FROM companies ORDER BY name COLLATE NOCASE"
        ).fetchall(),
        "applications": db.execute(
            """
            SELECT a.application_id, a.position_title, a.company_id, c.name AS company_name
            FROM applications a JOIN companies c ON c.company_id = a.company_id
            ORDER BY c.name COLLATE NOCASE, a.position_title COLLATE NOCASE
            """
        ).fetchall(),
        "contacts": db.execute(
            """
            SELECT p.contact_id, p.company_id, c.name AS company_name,
                   TRIM(COALESCE(p.first_name, '') || ' ' || p.last_name) AS name
            FROM contacts p JOIN companies c ON c.company_id = p.company_id
            ORDER BY c.name COLLATE NOCASE, p.last_name COLLATE NOCASE
            """
        ).fetchall(),
    }


def read_event_form():
    """Read and check the event form.

    Returns (form, errors, values): `form` to show the form again,
    `values` ready for the database.
    """
    f = request.form
    form = {
        "title": f.get("title", "").strip(),
        "event_type": f.get("event_type", "other"),
        "date": f.get("date", ""),
        "start_time": f.get("start_time", ""),
        "end_time": f.get("end_time", ""),
        "all_day": f.get("all_day") == "1",
        "location": f.get("location", "").strip(),
        "description": f.get("description", "").strip(),
        "company_id": _int_or_none(f.get("company_id")),
        "application_id": _int_or_none(f.get("application_id")),
        "contact_id": _int_or_none(f.get("contact_id")),
        # getlist: several checkboxes share the name "reminders".
        "reminders": sorted({m for m in map(_int_or_none, f.getlist("reminders"))
                             if m in REMINDER_PRESETS}),
    }
    errors = []

    if not form["title"]:
        errors.append(_("Bitte gib einen Titel an."))
    if form["event_type"] not in EVENT_TYPE_LABELS:
        errors.append(_("Bitte wähle eine gültige Art."))

    # --- Date and time -> start_at / end_at ---
    start_at = end_at = None
    try:
        day = date.fromisoformat(form["date"])
    except ValueError:
        day = None
        errors.append(_("Bitte gib ein gültiges Datum an."))

    if day and form["all_day"]:
        start_at = datetime.combine(day, time(0, 0))
    elif day:
        try:
            start_at = datetime.combine(day, time.fromisoformat(form["start_time"]))
        except ValueError:
            errors.append(_("Bitte gib eine Startzeit an (oder wähle „Ganztägig“)."))
        if form["end_time"]:
            try:
                end_at = datetime.combine(day, time.fromisoformat(form["end_time"]))
            except ValueError:
                errors.append(_("Die Endzeit ist ungültig."))
            else:
                if start_at and end_at < start_at:
                    errors.append(_("Die Endzeit liegt vor der Startzeit."))

    # --- Links: the application and the contact must fit the company ---
    db = get_db()
    company_id = form["company_id"]
    if company_id and not db.execute(
            "SELECT 1 FROM companies WHERE company_id = ?", (company_id,)).fetchone():
        errors.append(_("Unternehmen nicht gefunden."))

    # Whole sentences per case (not "{label} wurde nicht gefunden"):
    # other languages build such sentences differently.
    links = (
        ("application_id", "applications",
         N_("Die Bewerbung wurde nicht gefunden."),
         N_("Die Bewerbung gehört nicht zum gewählten Unternehmen.")),
        ("contact_id", "contacts",
         N_("Der Ansprechpartner wurde nicht gefunden."),
         N_("Der Ansprechpartner gehört nicht zum gewählten Unternehmen.")),
    )
    for key, table, not_found, wrong_company in links:
        if not form[key]:
            continue
        row = db.execute(f"SELECT company_id FROM {table} WHERE {key} = ?",
                         (form[key],)).fetchone()
        if row is None:
            errors.append(_(not_found))
        elif company_id and row["company_id"] != company_id:
            errors.append(_(wrong_company))
        else:
            # Chosen an application but no company? Take its company.
            company_id = row["company_id"]
    form["company_id"] = company_id

    values = {
        "title": form["title"],
        "event_type": form["event_type"],
        "start_at": start_at,
        "end_at": end_at,
        "all_day": 1 if form["all_day"] else 0,
        "location": form["location"] or None,
        "description": form["description"] or None,
        "company_id": company_id,
        "application_id": form["application_id"],
        "contact_id": form["contact_id"],
    }
    return form, errors, values


def save_reminders(event_id, start_at, minutes_list):
    """Replace the reminders of an event with the chosen ones."""
    db = get_db()
    db.execute("DELETE FROM reminders WHERE event_id = ?", (event_id,))
    already_started = start_at <= datetime.now()
    for minutes in minutes_list:
        remind_at = start_at - timedelta(minutes=minutes)
        # For an event in the past there is nothing to remind of.
        db.execute(
            "INSERT INTO reminders (event_id, remind_at, is_sent) VALUES (?, ?, ?)",
            (event_id, remind_at.strftime(DB_FORMAT), 1 if already_started else 0),
        )


def event_to_db_params(values):
    return (values["title"], values["event_type"],
            values["start_at"].strftime(DB_FORMAT),
            values["end_at"].strftime(DB_FORMAT) if values["end_at"] else None,
            values["all_day"], values["location"], values["description"],
            values["company_id"], values["application_id"], values["contact_id"])


def month_url(day):
    return url_for("calendar.index", month=day.strftime("%Y-%m"))


def render_form(form, event=None):
    return render_template("calendar/form.html", form=form, event=event,
                           reminder_presets=REMINDER_PRESETS, **form_choices())


# ---------------------------------------------------------------------------
# Month view
# ---------------------------------------------------------------------------

@bp.route("/")
def index():
    today = date.today()
    try:
        year, month = map(int, request.args.get("month", "").split("-"))
        first = date(year, month, 1)
    except ValueError:
        first = today.replace(day=1)

    # monthdatescalendar gives whole weeks (Monday to Sunday), including
    # the days of the previous/next month that fill the first/last week.
    weeks = pycal.Calendar(firstweekday=0).monthdatescalendar(first.year, first.month)
    grid_start = weeks[0][0]
    grid_end = weeks[-1][-1] + timedelta(days=1)

    db = get_db()
    rows = db.execute(
        """
        SELECT e.event_id, e.title, e.event_type, e.start_at, e.all_day,
               c.name AS company_name
        FROM events e
        LEFT JOIN companies c ON c.company_id = e.company_id
        WHERE e.start_at >= ? AND e.start_at < ?
        ORDER BY e.all_day DESC, e.start_at
        """,
        (grid_start.isoformat(), grid_end.isoformat()),
    ).fetchall()

    # Group by day: {'2026-12-15': [event, event], ...}
    events_by_day = defaultdict(list)
    for row in rows:
        events_by_day[row["start_at"][:10]].append(row)

    upcoming = db.execute(
        """
        SELECT e.event_id, e.title, e.event_type, e.start_at, e.all_day,
               c.name AS company_name
        FROM events e
        LEFT JOIN companies c ON c.company_id = e.company_id
        WHERE e.start_at >= datetime('now', 'localtime', 'start of day')
        ORDER BY e.start_at
        LIMIT 8
        """
    ).fetchall()

    return render_template(
        "calendar/index.html",
        weeks=weeks, first=first, today=today,
        month_title=f"{_(MONTH_NAMES[first.month - 1])} {first.year}",
        weekdays=[_(name) for name in WEEKDAYS], events_by_day=events_by_day,
        max_per_day=MAX_EVENTS_PER_DAY, upcoming=upcoming,
        prev_url=month_url(first - timedelta(days=1)),
        next_url=month_url(first + timedelta(days=31)),
        today_url=url_for("calendar.index"),
    )


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

@bp.route("/new", methods=("GET", "POST"))
def new():
    if request.method == "POST":
        form, errors, values = read_event_form()
        if not errors:
            db = get_db()
            event_id = db.execute(
                """
                INSERT INTO events (title, event_type, start_at, end_at, all_day,
                                    location, description, company_id,
                                    application_id, contact_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                event_to_db_params(values),
            ).lastrowid
            save_reminders(event_id, values["start_at"], form["reminders"])
            db.commit()
            flash(_("Termin gespeichert."), "success")
            return redirect(url_for("calendar.detail", event_id=event_id))
        for e in errors:
            flash(e, "error")
        return render_form(form)

    # Prefill from the link that opened the form:
    # ?date=2026-12-15, ?company_id=3 or ?application_id=7
    day = request.args.get("date", "")
    try:
        date.fromisoformat(day)
    except ValueError:
        day = date.today().isoformat()

    company_id = _int_or_none(request.args.get("company_id"))
    application_id = _int_or_none(request.args.get("application_id"))
    title = ""
    if application_id:
        row = get_db().execute(
            """
            SELECT a.company_id, a.position_title, c.name
            FROM applications a JOIN companies c ON c.company_id = a.company_id
            WHERE a.application_id = ?
            """,
            (application_id,),
        ).fetchone()
        if row:
            company_id = row["company_id"]
            title = _("Vorstellungsgespräch %(company)s", company=row["name"])
        else:
            application_id = None

    default_minutes = _int_or_none(get_setting("default_reminder_minutes", "60"))
    form = {
        "title": title, "event_type": "interview" if application_id else "other",
        "date": day, "start_time": "10:00", "end_time": "", "all_day": False,
        "location": "", "description": "",
        "company_id": company_id, "application_id": application_id, "contact_id": None,
        "reminders": [default_minutes] if default_minutes in REMINDER_PRESETS else [],
    }
    return render_form(form)


@bp.route("/<int:event_id>")
def detail(event_id):
    event = get_event(event_id)
    reminders = get_db().execute(
        "SELECT remind_at, is_sent FROM reminders WHERE event_id = ? ORDER BY remind_at",
        (event_id,),
    ).fetchall()
    start = datetime.strptime(event["start_at"], DB_FORMAT)
    return render_template("calendar/detail.html", event=event, reminders=reminders,
                           back_url=month_url(start))


@bp.route("/<int:event_id>/edit", methods=("GET", "POST"))
def edit(event_id):
    event = get_event(event_id)

    if request.method == "POST":
        form, errors, values = read_event_form()
        if not errors:
            db = get_db()
            db.execute(
                """
                UPDATE events
                SET title = ?, event_type = ?, start_at = ?, end_at = ?, all_day = ?,
                    location = ?, description = ?, company_id = ?,
                    application_id = ?, contact_id = ?,
                    updated_at = datetime('now', 'localtime')
                WHERE event_id = ?
                """,
                (*event_to_db_params(values), event_id),
            )
            save_reminders(event_id, values["start_at"], form["reminders"])
            db.commit()
            flash(_("Änderungen gespeichert."), "success")
            return redirect(url_for("calendar.detail", event_id=event_id))
        for e in errors:
            flash(e, "error")
        return render_form(form, event)

    # Turn the stored reminder times back into "minutes before".
    start = datetime.strptime(event["start_at"], DB_FORMAT)
    reminder_rows = get_db().execute(
        "SELECT remind_at FROM reminders WHERE event_id = ?", (event_id,)).fetchall()
    minutes = [int((start - datetime.strptime(r["remind_at"], DB_FORMAT)).total_seconds() // 60)
               for r in reminder_rows]

    form = {
        "title": event["title"], "event_type": event["event_type"],
        "date": event["start_at"][:10],
        "start_time": "" if event["all_day"] else event["start_at"][11:16],
        "end_time": event["end_at"][11:16] if event["end_at"] else "",
        "all_day": bool(event["all_day"]),
        "location": event["location"] or "", "description": event["description"] or "",
        "company_id": event["company_id"], "application_id": event["application_id"],
        "contact_id": event["contact_id"],
        "reminders": [m for m in minutes if m in REMINDER_PRESETS],
    }
    return render_form(form, event)


@bp.route("/<int:event_id>/delete", methods=("POST",))
def delete(event_id):
    event = get_event(event_id)
    db = get_db()
    db.execute("DELETE FROM events WHERE event_id = ?", (event_id,))  # reminders: CASCADE
    db.commit()
    flash(_("Termin „%(title)s“ gelöscht.", title=event["title"]), "success")
    return redirect(month_url(datetime.strptime(event["start_at"], DB_FORMAT)))


# ---------------------------------------------------------------------------
# Reminders
# ---------------------------------------------------------------------------

@bp.app_context_processor
def due_reminders():
    """Reminders that are due, shown as a banner on every page.

    app_context_processor: runs for every template of the whole app,
    not only for the calendar pages.
    """
    if get_setting("notifications_enabled", "1") != "1":
        return {"due_reminders": []}
    rows = get_db().execute(
        """
        SELECT r.reminder_id, e.event_id, e.title, e.start_at, e.all_day
        FROM reminders r
        JOIN events e ON e.event_id = r.event_id
        WHERE r.is_sent = 0
          AND r.remind_at <= datetime('now', 'localtime')
          AND e.start_at >= datetime('now', 'localtime', '-1 day')
        ORDER BY e.start_at
        """
    ).fetchall()
    return {"due_reminders": rows}


@bp.route("/reminders/<int:reminder_id>/dismiss", methods=("POST",))
def dismiss_reminder(reminder_id):
    db = get_db()
    db.execute("UPDATE reminders SET is_sent = 1 WHERE reminder_id = ?", (reminder_id,))
    db.commit()
    # Back to the page the user was on. Only paths inside this app are
    # accepted ("/..."), never a full address to another website.
    next_url = request.form.get("next", "")
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = url_for("calendar.index")
    return redirect(next_url)
