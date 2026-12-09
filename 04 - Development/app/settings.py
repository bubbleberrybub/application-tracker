"""Settings page (Einstellungen): display, reminders and a database backup."""

import io
from datetime import date

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, send_file, url_for)

from .db import get_db, get_settings, save_settings
from .events import REMINDER_PRESETS
from .labels import DATE_FORMATS, TIME_FORMATS

bp = Blueprint("settings", __name__, url_prefix="/settings")

# Value in the database -> text in the form.
LANGUAGES = {"de": "Deutsch", "en": "English", "ru": "Русский"}
# Only German texts exist so far; the others are shown but disabled.
AVAILABLE_LANGUAGES = ("de",)

THEMES = {"dark": "Dunkel", "light": "Hell"}

TIME_FORMAT_LABELS = {"24h": "24 Stunden (14:30)", "12h": "12 Stunden (2:30 PM)"}

# 0 = new events get no reminder by default.
REMINDER_DEFAULTS = {0: "Keine Erinnerung", **REMINDER_PRESETS}

# Example date for the format list: shows what each option looks like.
SAMPLE_DATE = date(2026, 12, 31)

# Tables whose row count is shown in the "Daten" section.
DATA_TABLES = {
    "applications": "Bewerbungen",
    "companies": "Unternehmen",
    "contacts": "Ansprechpartner",
    "communications": "Kommunikation",
    "events": "Termine",
}


def read_settings_form():
    """Check the submitted form. Returns (values, errors).

    Every value must be one of the offered choices: a forged request
    cannot write anything else into the settings table.
    """
    f = request.form
    errors = []
    values = {
        "language": f.get("language", ""),
        "date_format": f.get("date_format", ""),
        "time_format": f.get("time_format", ""),
        "theme": f.get("theme", ""),
        # An unchecked checkbox is not sent at all, so "missing" means off.
        "notifications_enabled": "1" if f.get("notifications_enabled") else "0",
        "default_reminder_minutes": f.get("default_reminder_minutes", ""),
    }

    if values["language"] not in AVAILABLE_LANGUAGES:
        errors.append("Diese Sprache ist noch nicht verfügbar.")
    if values["date_format"] not in DATE_FORMATS:
        errors.append("Ungültiges Datumsformat.")
    if values["time_format"] not in TIME_FORMATS:
        errors.append("Ungültiges Zeitformat.")
    if values["theme"] not in THEMES:
        errors.append("Ungültiges Farbschema.")
    try:
        if int(values["default_reminder_minutes"]) not in REMINDER_DEFAULTS:
            raise ValueError
    except ValueError:
        errors.append("Ungültige Standard-Erinnerung.")

    return values, errors


@bp.route("/", methods=("GET", "POST"))
def index():
    if request.method == "POST":
        values, errors = read_settings_form()
        if errors:
            for message in errors:
                flash(message, "error")
            form = values
        else:
            save_settings(values)
            flash("Einstellungen gespeichert.", "success")
            # Post/Redirect/Get, like everywhere else in the app.
            return redirect(url_for("settings.index"))
    else:
        form = dict(get_settings())

    db = get_db()
    counts = {
        label: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table, label in DATA_TABLES.items()  # table names are fixed above
    }

    return render_template(
        "settings.html",
        form=form,
        languages=LANGUAGES,
        available_languages=AVAILABLE_LANGUAGES,
        date_formats={key: SAMPLE_DATE.strftime(pattern)
                      for key, pattern in DATE_FORMATS.items()},
        time_formats=TIME_FORMAT_LABELS,
        themes=THEMES,
        reminder_defaults=REMINDER_DEFAULTS,
        counts=counts,
        database_path=current_app.config["DATABASE"],
    ), 400 if request.method == "POST" else 200


@bp.route("/backup")
def backup():
    """Download a copy of the whole database as one file."""
    # serialize() gives the database as bytes, consistent even while the
    # app is running (better than copying the file on disk).
    data = get_db().serialize()
    return send_file(
        io.BytesIO(data),
        mimetype="application/vnd.sqlite3",
        as_attachment=True,
        download_name=f"application-tracker-backup-{date.today().isoformat()}.sqlite",
    )


@bp.app_context_processor
def inject_settings():
    """`app_settings` in every template, e.g. for the colour theme in base.html."""
    return {"app_settings": get_settings()}
