"""Bewerbungen: list, create, edit, details, status changes, delete."""

from datetime import date

from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, url_for)

from .db import get_db
from .i18n import N_, _
from .labels import ACTIVE_STATUSES, APPLICATION_TYPE_LABELS, STATUS_LABELS

bp = Blueprint("applications", __name__, url_prefix="/applications")

# Sort options: URL value -> (label, ORDER BY clause).
# The SQL comes only from this dictionary, never from user input.
_STATUS_ORDER = " ".join(
    f"WHEN '{code}' THEN {i}" for i, code in enumerate(STATUS_LABELS))
SORT_OPTIONS = {
    "updated": (N_("Zuletzt geändert"), "a.updated_at DESC, a.application_id DESC"),
    "applied": (N_("Bewerbungsdatum"), "a.applied_date IS NULL, a.applied_date DESC"),
    "company": (N_("Unternehmen A–Z"),
                "c.name COLLATE NOCASE, a.position_title COLLATE NOCASE"),
    "status": (N_("Status"), f"CASE a.status {_STATUS_ORDER} END, a.updated_at DESC"),
}

# Form fields of an application.
FIELDS = ("position_title", "company_name", "contact_id", "application_type",
          "status", "applied_date", "start_date", "location", "source",
          "job_url", "notes")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_application(application_id):
    """Load one application with its company name, or show 404."""
    row = get_db().execute(
        """
        SELECT a.*, c.name AS company_name,
               TRIM(COALESCE(ct.first_name, '') || ' ' || ct.last_name) AS contact_name,
               ct.position AS contact_position, ct.email AS contact_email,
               ct.phone AS contact_phone
        FROM applications a
        JOIN companies c ON c.company_id = a.company_id
        LEFT JOIN contacts ct ON ct.contact_id = a.contact_id
        WHERE a.application_id = ?
        """,
        (application_id,),
    ).fetchone()
    if row is None:
        abort(404)
    return row


def read_form():
    """Read and check the form. Returns (values, list of error messages)."""
    form = {key: request.form.get(key, "").strip() for key in FIELDS}
    errors = []

    if not form["position_title"]:
        errors.append(_("Bitte gib eine Position an."))
    check_contact(form, errors)
    if not form["company_name"]:
        errors.append(_("Bitte gib ein Unternehmen an."))
    if form["application_type"] not in APPLICATION_TYPE_LABELS:
        errors.append(_("Bitte wähle eine gültige Art."))
    if form["status"] not in STATUS_LABELS:
        errors.append(_("Bitte wähle einen gültigen Status."))
    for key, message in (("applied_date", N_("Beworben am: ungültiges Datum.")),
                         ("start_date", N_("Startdatum: ungültiges Datum."))):
        if form[key]:
            try:
                date.fromisoformat(form[key])
            except ValueError:
                errors.append(_(message))
    if form["job_url"] and not form["job_url"].startswith(("http://", "https://")):
        errors.append(_("Der Link muss mit http:// oder https:// beginnen."))

    # Sent today if the user marks it as sent without a date.
    if form["status"] == "submitted" and not form["applied_date"]:
        form["applied_date"] = date.today().isoformat()

    return form, errors


def check_contact(form, errors):
    """The contact person must work at the company of the application.

    The company is typed as a name, so the check compares names in the
    same way find_or_create_company() finds the company (ignoring case).
    No company typed yet? Then it is taken from the contact.
    """
    try:
        form["contact_id"] = int(form["contact_id"]) if form["contact_id"] else None
    except ValueError:
        form["contact_id"] = None
    if form["contact_id"] is None:
        return
    row = get_db().execute(
        """
        SELECT c.name, c.name = ? COLLATE NOCASE AS same_company
        FROM contacts ct
        JOIN companies c ON c.company_id = ct.company_id
        WHERE ct.contact_id = ?
        """,
        (form["company_name"], form["contact_id"]),
    ).fetchone()
    if row is None:
        errors.append(_("Der Ansprechpartner wurde nicht gefunden."))
    elif not form["company_name"]:
        form["company_name"] = row["name"]
    elif not row["same_company"]:
        errors.append(_("Der Ansprechpartner gehört nicht zum gewählten Unternehmen."))


def contact_choices():
    """All contacts with their company, for the select list in the form."""
    return get_db().execute(
        """
        SELECT ct.contact_id, c.name AS company_name, ct.position,
               TRIM(COALESCE(ct.first_name, '') || ' ' || ct.last_name) AS name
        FROM contacts ct
        JOIN companies c ON c.company_id = ct.company_id
        ORDER BY c.name COLLATE NOCASE, ct.last_name COLLATE NOCASE
        """
    ).fetchall()


def find_or_create_company(name):
    """Return the ID of the company with this name; create it if new."""
    db = get_db()
    row = db.execute(
        "SELECT company_id FROM companies WHERE name = ? COLLATE NOCASE",
        (name,),
    ).fetchone()
    if row:
        return row["company_id"]
    return db.execute(
        "INSERT INTO companies (name) VALUES (?)", (name,)).lastrowid


def company_names():
    """All company names, for the suggestion list in the form."""
    rows = get_db().execute(
        "SELECT name FROM companies ORDER BY name COLLATE NOCASE").fetchall()
    return [r["name"] for r in rows]


def _or_none(value):
    """Store empty form fields as NULL in the database."""
    return value or None


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@bp.route("/")
def index():
    db = get_db()

    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    app_type = request.args.get("type", "")
    sort = request.args.get("sort", "updated")
    if sort not in SORT_OPTIONS:
        sort = "updated"

    # Build the WHERE part step by step. Values always go in as
    # parameters (?), so user input can never change the SQL.
    where, params = [], []
    if q:
        where.append("(a.position_title LIKE ? OR c.name LIKE ? OR a.location LIKE ?)")
        params += [f"%{q}%"] * 3
    if status == "active":
        where.append(f"a.status IN ({','.join('?' * len(ACTIVE_STATUSES))})")
        params += ACTIVE_STATUSES
    elif status in STATUS_LABELS:
        where.append("a.status = ?")
        params.append(status)
    if app_type in APPLICATION_TYPE_LABELS:
        where.append("a.application_type = ?")
        params.append(app_type)

    sql = """
        SELECT a.application_id, a.position_title, a.application_type,
               a.status, a.applied_date, a.location, a.company_id,
               c.name AS company_name
        FROM applications a
        JOIN companies c ON c.company_id = a.company_id
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY " + SORT_OPTIONS[sort][1]
    applications = db.execute(sql, params).fetchall()

    # Numbers for the status chips (without search/type filter).
    counts = dict(db.execute(
        "SELECT status, COUNT(*) FROM applications GROUP BY status").fetchall())
    total = sum(counts.values())
    active = sum(counts.get(s, 0) for s in ACTIVE_STATUSES)

    def filter_url(**changes):
        """URL of this page with some filters changed; empty ones left out."""
        args = {"q": q, "status": status, "type": app_type, "sort": sort}
        args.update(changes)
        if args["sort"] == "updated":
            args["sort"] = ""
        return url_for("applications.index", **{k: v for k, v in args.items() if v})

    return render_template(
        "applications/list.html",
        applications=applications,
        q=q, status=status, app_type=app_type, sort=sort,
        sort_options=SORT_OPTIONS,
        counts=counts, total=total, active=active,
        filter_url=filter_url,
    )


@bp.route("/new", methods=("GET", "POST"))
def new():
    if request.method == "POST":
        form, errors = read_form()
        if not errors:
            db = get_db()
            company_id = find_or_create_company(form["company_name"])
            application_id = db.execute(
                """
                INSERT INTO applications
                    (company_id, contact_id, position_title, application_type, status,
                     applied_date, start_date, location, source, job_url, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (company_id, form["contact_id"], form["position_title"], form["application_type"],
                 form["status"], _or_none(form["applied_date"]),
                 _or_none(form["start_date"]), _or_none(form["location"]),
                 _or_none(form["source"]), _or_none(form["job_url"]),
                 _or_none(form["notes"])),
            ).lastrowid
            db.commit()
            flash(_("Bewerbung gespeichert."), "success")
            return redirect(url_for("applications.detail",
                                    application_id=application_id))
        for e in errors:
            flash(e, "error")
    else:
        form = {key: "" for key in FIELDS}
        form.update(application_type="job", status="draft")
        # From the company page: /applications/new?company=Bosch
        form["company_name"] = request.args.get("company", "").strip()
        # From a contact person: /applications/new?contact=3
        # The company is taken from the database, not from the URL,
        # so contact and company always belong together.
        contact = get_db().execute(
            """
            SELECT ct.contact_id, c.name
            FROM contacts ct
            JOIN companies c ON c.company_id = ct.company_id
            WHERE ct.contact_id = ?
            """,
            (request.args.get("contact", type=int),),
        ).fetchone()
        if contact:
            form["contact_id"] = contact["contact_id"]
            form["company_name"] = contact["name"]

    return render_template("applications/form.html", form=form,
                           companies=company_names(), contacts=contact_choices(),
                           application=None)


@bp.route("/<int:application_id>")
def detail(application_id):
    db = get_db()
    application = get_application(application_id)
    history = db.execute(
        """
        SELECT old_status, new_status, changed_at, note
        FROM status_history
        WHERE application_id = ?
        ORDER BY changed_at DESC, history_id DESC
        """,
        (application_id,),
    ).fetchall()
    communications = db.execute(
        """
        SELECT communication_id, channel, direction, subject, occurred_at
        FROM communications
        WHERE application_id = ?
        ORDER BY occurred_at DESC
        """,
        (application_id,),
    ).fetchall()
    events = db.execute(
        """
        SELECT event_id, title, event_type, start_at, all_day
        FROM events
        WHERE application_id = ?
        ORDER BY start_at
        """,
        (application_id,),
    ).fetchall()
    return render_template(
        "applications/detail.html",
        application=application, history=history,
        communications=communications, events=events,
    )


@bp.route("/<int:application_id>/edit", methods=("GET", "POST"))
def edit(application_id):
    application = get_application(application_id)

    if request.method == "POST":
        form, errors = read_form()
        if not errors:
            db = get_db()
            company_id = find_or_create_company(form["company_name"])
            db.execute(
                """
                UPDATE applications
                SET company_id = ?, contact_id = ?, position_title = ?, application_type = ?,
                    status = ?, applied_date = ?, start_date = ?, location = ?,
                    source = ?, job_url = ?, notes = ?,
                    updated_at = datetime('now', 'localtime')
                WHERE application_id = ?
                """,
                (company_id, form["contact_id"], form["position_title"],
                 form["application_type"], form["status"],
                 _or_none(form["applied_date"]),
                 _or_none(form["start_date"]), _or_none(form["location"]),
                 _or_none(form["source"]), _or_none(form["job_url"]),
                 _or_none(form["notes"]), application_id),
            )
            db.commit()
            flash(_("Änderungen gespeichert."), "success")
            return redirect(url_for("applications.detail",
                                    application_id=application_id))
        for e in errors:
            flash(e, "error")
    else:
        form = {key: application[key] or "" for key in FIELDS}

    return render_template("applications/form.html", form=form,
                           companies=company_names(), contacts=contact_choices(),
                           application=application)


@bp.route("/<int:application_id>/status", methods=("POST",))
def change_status(application_id):
    application = get_application(application_id)
    new_status = request.form.get("status", "")
    note = request.form.get("note", "").strip()

    if new_status not in STATUS_LABELS:
        flash(_("Bitte wähle einen gültigen Status."), "error")
    elif new_status == application["status"]:
        flash(_("Der Status ist bereits gesetzt."), "error")
    else:
        db = get_db()
        # The trigger in schema.sql writes the change to status_history.
        db.execute(
            """
            UPDATE applications
            SET status = ?,
                applied_date = CASE WHEN ? = 'submitted' AND applied_date IS NULL
                                    THEN date('now', 'localtime')
                                    ELSE applied_date END,
                updated_at = datetime('now', 'localtime')
            WHERE application_id = ?
            """,
            (new_status, new_status, application_id),
        )
        if note:
            db.execute(
                """
                UPDATE status_history SET note = ?
                WHERE history_id = (SELECT MAX(history_id) FROM status_history
                                    WHERE application_id = ?)
                """,
                (note, application_id),
            )
        db.commit()
        flash(_("Status geändert: %(status)s.",
                status=_(STATUS_LABELS[new_status])), "success")

    return redirect(url_for("applications.detail", application_id=application_id))


@bp.route("/<int:application_id>/delete", methods=("POST",))
def delete(application_id):
    application = get_application(application_id)
    db = get_db()
    db.execute("DELETE FROM applications WHERE application_id = ?",
               (application_id,))
    db.commit()
    flash(_("Bewerbung „%(title)s“ gelöscht.",
            title=application["position_title"]), "success")
    return redirect(url_for("applications.index"))
