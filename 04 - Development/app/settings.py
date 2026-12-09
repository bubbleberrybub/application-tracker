"""Settings page (Einstellungen): display, reminders, backup and restore."""

import io
import os
import sqlite3
from datetime import date, datetime

from flask import (Blueprint, current_app, flash, g, redirect, render_template,
                   request, send_file, url_for)
from werkzeug.exceptions import RequestEntityTooLarge

from .db import get_db, get_settings, save_settings
from .events import REMINDER_PRESETS
from .i18n import AVAILABLE_LANGUAGES, LANGUAGES, N_, _
from .labels import DATE_FORMATS, TIME_FORMATS

bp = Blueprint("settings", __name__, url_prefix="/settings")

THEMES = {"dark": N_("Dunkel"), "light": N_("Hell")}

TIME_FORMAT_LABELS = {"24h": N_("24 Stunden (14:30)"), "12h": N_("12 Stunden (2:30 PM)")}

# 0 = new events get no reminder by default.
REMINDER_DEFAULTS = {0: N_("Keine Erinnerung"), **REMINDER_PRESETS}

# Example date for the format list: shows what each option looks like.
SAMPLE_DATE = date(2026, 12, 31)

# Tables whose row count is shown in the "Daten" section.
DATA_TABLES = {
    "applications": N_("Bewerbungen"),
    "companies": N_("Unternehmen"),
    "contacts": N_("Ansprechpartner"),
    "communications": N_("Kommunikation"),
    "events": N_("Termine"),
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
        errors.append(_("Diese Sprache ist noch nicht verfügbar."))
    if values["date_format"] not in DATE_FORMATS:
        errors.append(_("Ungültiges Datumsformat."))
    if values["time_format"] not in TIME_FORMATS:
        errors.append(_("Ungültiges Zeitformat."))
    if values["theme"] not in THEMES:
        errors.append(_("Ungültiges Farbschema."))
    try:
        if int(values["default_reminder_minutes"]) not in REMINDER_DEFAULTS:
            raise ValueError
    except ValueError:
        errors.append(_("Ungültige Standard-Erinnerung."))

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
            flash(_("Einstellungen gespeichert."), "success")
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


# Every SQLite file starts with these 16 bytes.
SQLITE_HEADER = b"SQLite format 3\x00"

# Upper limit for an uploaded backup. Your real database is far smaller.
MAX_BACKUP_BYTES = 50 * 1024 * 1024


def table_columns(connection):
    """{'companies': {'company_id', 'name', ...}, ...} for every table."""
    tables = [row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE 'sqlite_%'")]
    return {
        table: {row[1] for row in connection.execute(
            "SELECT * FROM pragma_table_info(?)", (table,))}
        for table in tables
    }


def open_backup(data):
    """Check an uploaded backup. Returns (connection, error).

    The file is opened in memory only, so a broken or foreign file
    never touches the real database.
    """
    if not data.startswith(SQLITE_HEADER):
        return None, _("Das ist keine Backup-Datei (keine SQLite-Datenbank).")

    backup_db = sqlite3.connect(":memory:")
    try:
        backup_db.deserialize(data)
        if backup_db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError
        has_broken_links = backup_db.execute("PRAGMA foreign_key_check").fetchone()
    except sqlite3.DatabaseError:
        backup_db.close()
        return None, _("Die Backup-Datei ist beschädigt.")

    # Compare with an empty database built from schema.sql: every table and
    # column the app needs must be there.
    expected_db = sqlite3.connect(":memory:")
    with current_app.open_resource("schema.sql") as f:
        expected_db.executescript(f.read().decode("utf-8"))
    expected = table_columns(expected_db)
    expected_db.close()
    found = table_columns(backup_db)
    fits = all(columns <= found.get(table, set())
               for table, columns in expected.items())

    if not fits:
        backup_db.close()
        return None, _("Diese Datei ist kein Backup von Application Tracker.")
    if has_broken_links:
        backup_db.close()
        return None, _("Die Backup-Datei enthält fehlerhafte Verknüpfungen.")
    return backup_db, None


def save_safety_copy():
    """Store the current database in instance/backups/ before overwriting it.

    Returns the file name, so the user can be told where it is.
    """
    folder = os.path.join(current_app.instance_path, "backups")
    os.makedirs(folder, exist_ok=True)
    name = f"before-restore-{datetime.now():%Y-%m-%d_%H-%M-%S}.sqlite"
    with open(os.path.join(folder, name), "wb") as f:
        f.write(get_db().serialize())
    return name


@bp.route("/restore", methods=("POST",))
def restore():
    """Replace the whole database with an uploaded backup file."""
    try:
        upload = request.files.get("backup_file")
    except RequestEntityTooLarge:  # bigger than MAX_CONTENT_LENGTH
        flash(_("Die Datei ist zu groß."), "error")
        return redirect(url_for("settings.index"))

    if not upload or not upload.filename:
        flash(_("Bitte wähle eine Backup-Datei aus."), "error")
        return redirect(url_for("settings.index"))

    if not request.form.get("confirm"):
        flash(_("Bitte bestätige, dass die aktuellen Daten ersetzt werden."), "error")
        return redirect(url_for("settings.index"))

    data = upload.read(MAX_BACKUP_BYTES + 1)
    if len(data) > MAX_BACKUP_BYTES:
        flash(_("Die Datei ist zu groß."), "error")
        return redirect(url_for("settings.index"))

    backup_db, error = open_backup(data)
    if error:
        flash(error, "error")
        return redirect(url_for("settings.index"))

    safety_name = save_safety_copy()

    db = get_db()
    db.commit()  # the copy below needs a connection without an open transaction
    # SQLite's backup function copies the checked database page by page into
    # the real file, in one step: either everything is replaced or nothing.
    backup_db.backup(db)
    backup_db.close()
    g.pop("settings", None)  # language, theme etc. may have changed

    message = _("Backup wiederhergestellt. Die vorherigen Daten wurden als „%(name)s“ im Ordner „backups“ gesichert.",
                name=safety_name)
    flash(message, "success")
    return redirect(url_for("settings.index"))


@bp.app_context_processor
def inject_settings():
    """`app_settings` in every template, e.g. for the colour theme in base.html."""
    return {"app_settings": get_settings()}
