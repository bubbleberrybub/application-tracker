"""Unternehmen: list, create, edit, details, contact persons, communication."""

from datetime import datetime

from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, url_for)

from .db import get_db
from .i18n import N_, _
from .labels import ACTIVE_STATUSES, CHANNEL_LABELS, DIRECTION_LABELS

bp = Blueprint("companies", __name__, url_prefix="/companies")

COMPANY_FIELDS = ("name", "industry", "website", "email", "phone",
                  "street", "postal_code", "city", "country", "notes")
CONTACT_FIELDS = ("first_name", "last_name", "position", "email", "phone", "notes")

# Sort options: URL value -> (label, ORDER BY clause). Fixed SQL only.
SORT_OPTIONS = {
    "name": (N_("Name A–Z"), "c.name COLLATE NOCASE"),
    "recent": (N_("Zuletzt geändert"), "c.updated_at DESC, c.company_id DESC"),
    "applications": (N_("Meiste Bewerbungen"),
                     "application_count DESC, c.name COLLATE NOCASE"),
    "last_contact": (N_("Letzter Kontakt"), "last_contact IS NULL, last_contact DESC"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _or_none(value):
    """Store empty form fields as NULL in the database."""
    return value or None


def get_company(company_id):
    row = get_db().execute(
        "SELECT * FROM companies WHERE company_id = ?", (company_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def get_contact(contact_id):
    row = get_db().execute(
        "SELECT * FROM contacts WHERE contact_id = ?", (contact_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def check_email(value, errors):
    # A simple check is enough here: the address is only stored, not used
    # to send mail. Exact e-mail validation is surprisingly complicated.
    if value and ("@" not in value or " " in value):
        errors.append(_("Bitte gib eine gültige E-Mail-Adresse an."))


def read_company_form(company_id=None):
    """Read and check the company form. Returns (values, errors)."""
    form = {key: request.form.get(key, "").strip() for key in COMPANY_FIELDS}
    errors = []

    if not form["name"]:
        errors.append(_("Bitte gib einen Namen an."))
    else:
        # No two companies with the same name (ignoring upper/lower case).
        # "company_id IS NOT ?" skips the company that is being edited.
        duplicate = get_db().execute(
            """
            SELECT 1 FROM companies
            WHERE name = ? COLLATE NOCASE AND company_id IS NOT ?
            """,
            (form["name"], company_id),
        ).fetchone()
        if duplicate:
            errors.append(_("Ein Unternehmen mit diesem Namen gibt es bereits."))

    # "bosch.de" -> "https://bosch.de", so the link works.
    if form["website"] and not form["website"].startswith(("http://", "https://")):
        form["website"] = "https://" + form["website"]

    check_email(form["email"], errors)
    return form, errors


def read_contact_form():
    form = {key: request.form.get(key, "").strip() for key in CONTACT_FIELDS}
    errors = []
    if not form["last_name"]:
        errors.append(_("Bitte gib einen Nachnamen an."))
    check_email(form["email"], errors)
    return form, errors


def parse_datetime_local(value):
    """'2026-12-03T14:20' (from <input type=datetime-local>) -> '2026-12-03 14:20:00'."""
    return datetime.strptime(value, "%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M:00")


def belongs_to_company(table, id_column, row_id, company_id):
    """Check that an application/contact really belongs to this company."""
    return get_db().execute(
        f"SELECT 1 FROM {table} WHERE {id_column} = ? AND company_id = ?",
        (row_id, company_id),
    ).fetchone() is not None


def detail_url(company_id, anchor=None):
    """URL of the company page, optionally jumping to a section (#contacts)."""
    return url_for("companies.detail", company_id=company_id, _anchor=anchor)


# ---------------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------------

@bp.route("/")
def index():
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "name")
    if sort not in SORT_OPTIONS:
        sort = "name"

    where, params = "", []
    if q:
        where = "WHERE c.name LIKE ? OR c.city LIKE ? OR c.industry LIKE ?"
        params = [f"%{q}%"] * 3

    active = ",".join("?" * len(ACTIVE_STATUSES))
    # LEFT JOIN keeps companies without applications (count = 0).
    # GROUP BY makes one row per company; COUNT/SUM count its applications.
    companies = get_db().execute(
        f"""
        SELECT c.company_id, c.name, c.industry, c.city,
               COUNT(a.application_id) AS application_count,
               COALESCE(SUM(a.status IN ({active})), 0) AS active_count,
               (SELECT MAX(m.occurred_at) FROM communications m
                WHERE m.company_id = c.company_id) AS last_contact
        FROM companies c
        LEFT JOIN applications a ON a.company_id = c.company_id
        {where}
        GROUP BY c.company_id
        ORDER BY {SORT_OPTIONS[sort][1]}
        """,
        [*ACTIVE_STATUSES, *params],
    ).fetchall()

    total = get_db().execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    return render_template("companies/list.html", companies=companies, total=total,
                           q=q, sort=sort, sort_options=SORT_OPTIONS)


@bp.route("/new", methods=("GET", "POST"))
def new():
    if request.method == "POST":
        form, errors = read_company_form()
        if not errors:
            db = get_db()
            company_id = db.execute(
                f"""
                INSERT INTO companies ({", ".join(COMPANY_FIELDS)})
                VALUES ({", ".join("?" * len(COMPANY_FIELDS))})
                """,
                [_or_none(form[k]) for k in COMPANY_FIELDS],
            ).lastrowid
            db.commit()
            flash(_("Unternehmen gespeichert."), "success")
            return redirect(detail_url(company_id))
        for e in errors:
            flash(e, "error")
    else:
        form = {key: "" for key in COMPANY_FIELDS}
        form["country"] = _("Deutschland")

    return render_template("companies/form.html", form=form, company=None)


@bp.route("/<int:company_id>")
def detail(company_id):
    db = get_db()
    company = get_company(company_id)

    contacts = db.execute(
        """
        SELECT * FROM contacts WHERE company_id = ?
        ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE
        """,
        (company_id,),
    ).fetchall()

    applications = db.execute(
        """
        SELECT application_id, position_title, application_type, status, applied_date
        FROM applications WHERE company_id = ?
        ORDER BY updated_at DESC
        """,
        (company_id,),
    ).fetchall()

    # LEFT JOIN: the contact and the application are optional.
    communications = db.execute(
        """
        SELECT m.*, a.position_title,
               TRIM(COALESCE(p.first_name, '') || ' ' || p.last_name) AS contact_name
        FROM communications m
        LEFT JOIN applications a ON a.application_id = m.application_id
        LEFT JOIN contacts p ON p.contact_id = m.contact_id
        WHERE m.company_id = ?
        ORDER BY m.occurred_at DESC, m.communication_id DESC
        """,
        (company_id,),
    ).fetchall()

    events = db.execute(
        "SELECT event_id, title, event_type, start_at, all_day FROM events WHERE company_id = ? ORDER BY start_at",
        (company_id,),
    ).fetchall()

    return render_template(
        "companies/detail.html",
        company=company, contacts=contacts, applications=applications,
        communications=communications, events=events,
        now=datetime.now().strftime("%Y-%m-%dT%H:%M"),
    )


@bp.route("/<int:company_id>/edit", methods=("GET", "POST"))
def edit(company_id):
    company = get_company(company_id)

    if request.method == "POST":
        form, errors = read_company_form(company_id)
        if not errors:
            db = get_db()
            assignments = ", ".join(f"{k} = ?" for k in COMPANY_FIELDS)
            db.execute(
                f"""
                UPDATE companies
                SET {assignments}, updated_at = datetime('now', 'localtime')
                WHERE company_id = ?
                """,
                [*(_or_none(form[k]) for k in COMPANY_FIELDS), company_id],
            )
            db.commit()
            flash(_("Änderungen gespeichert."), "success")
            return redirect(detail_url(company_id))
        for e in errors:
            flash(e, "error")
    else:
        form = {key: company[key] or "" for key in COMPANY_FIELDS}

    return render_template("companies/form.html", form=form, company=company)


@bp.route("/<int:company_id>/delete", methods=("POST",))
def delete(company_id):
    company = get_company(company_id)
    db = get_db()
    count = db.execute("SELECT COUNT(*) FROM applications WHERE company_id = ?",
                       (company_id,)).fetchone()[0]
    if count:
        # The database would refuse anyway (ON DELETE RESTRICT); here the
        # user gets a clear message instead of an error page.
        flash(_("„%(name)s“ hat noch Bewerbungen (%(count)s). Lösche zuerst die Bewerbungen.",
                name=company["name"], count=count), "error")
        return redirect(detail_url(company_id))

    # Contacts, communications and events are deleted automatically (CASCADE).
    db.execute("DELETE FROM companies WHERE company_id = ?", (company_id,))
    db.commit()
    flash(_("Unternehmen „%(name)s“ gelöscht.", name=company["name"]), "success")
    return redirect(url_for("companies.index"))


# ---------------------------------------------------------------------------
# Contact persons
# ---------------------------------------------------------------------------

@bp.route("/<int:company_id>/contacts", methods=("POST",))
def add_contact(company_id):
    get_company(company_id)
    form, errors = read_contact_form()
    if errors:
        for e in errors:
            flash(e, "error")
    else:
        db = get_db()
        db.execute(
            f"""
            INSERT INTO contacts (company_id, {", ".join(CONTACT_FIELDS)})
            VALUES (?, {", ".join("?" * len(CONTACT_FIELDS))})
            """,
            [company_id, *(_or_none(form[k]) for k in CONTACT_FIELDS)],
        )
        db.commit()
        flash(_("Ansprechpartner hinzugefügt."), "success")
    return redirect(detail_url(company_id, "contacts"))


@bp.route("/contacts/<int:contact_id>/edit", methods=("GET", "POST"))
def edit_contact(contact_id):
    contact = get_contact(contact_id)
    company = get_company(contact["company_id"])

    if request.method == "POST":
        form, errors = read_contact_form()
        if not errors:
            db = get_db()
            assignments = ", ".join(f"{k} = ?" for k in CONTACT_FIELDS)
            db.execute(
                f"""
                UPDATE contacts
                SET {assignments}, updated_at = datetime('now', 'localtime')
                WHERE contact_id = ?
                """,
                [*(_or_none(form[k]) for k in CONTACT_FIELDS), contact_id],
            )
            db.commit()
            flash(_("Ansprechpartner gespeichert."), "success")
            return redirect(detail_url(company["company_id"], "contacts"))
        for e in errors:
            flash(e, "error")
    else:
        form = {key: contact[key] or "" for key in CONTACT_FIELDS}

    return render_template("companies/contact_form.html", form=form,
                           contact=contact, company=company)


@bp.route("/contacts/<int:contact_id>/delete", methods=("POST",))
def delete_contact(contact_id):
    contact = get_contact(contact_id)
    db = get_db()
    # Applications, communications and events keep existing; their link
    # to this person is cleared (ON DELETE SET NULL).
    db.execute("DELETE FROM contacts WHERE contact_id = ?", (contact_id,))
    db.commit()
    flash(_("Ansprechpartner gelöscht."), "success")
    return redirect(detail_url(contact["company_id"], "contacts"))


# ---------------------------------------------------------------------------
# Communication history
# ---------------------------------------------------------------------------

COMMUNICATION_FIELDS = ("channel", "direction", "occurred_at", "contact_id",
                        "application_id", "subject", "content")


def read_communication_form(company_id):
    """Read and check the communication form. Returns (form, errors, values).

    form: the raw text, to show the form again after an error.
    values: ready for the database (empty fields as NULL).
    Used by "add" and "edit", so both follow the same rules.
    """
    form = {key: request.form.get(key, "").strip() for key in COMMUNICATION_FIELDS}
    errors = []

    if form["channel"] not in CHANNEL_LABELS:
        errors.append(_("Bitte wähle einen gültigen Kanal."))
    if form["direction"] not in DIRECTION_LABELS:
        errors.append(_("Bitte wähle eine Richtung."))
    if not form["subject"] and not form["content"]:
        errors.append(_("Bitte gib einen Betreff oder einen Inhalt an."))
    occurred_at = None
    try:
        occurred_at = parse_datetime_local(form["occurred_at"])
    except ValueError:
        errors.append(_("Bitte gib Datum und Uhrzeit an."))

    # The database cannot check that the application and the contact belong
    # to the SAME company, so the code does it.
    if form["application_id"] and not belongs_to_company(
            "applications", "application_id", form["application_id"], company_id):
        errors.append(_("Diese Bewerbung gehört nicht zu diesem Unternehmen."))
    if form["contact_id"] and not belongs_to_company(
            "contacts", "contact_id", form["contact_id"], company_id):
        errors.append(_("Dieser Ansprechpartner gehört nicht zu diesem Unternehmen."))

    values = (
        _or_none(form["application_id"]), _or_none(form["contact_id"]),
        form["channel"], form["direction"],
        _or_none(form["subject"]), _or_none(form["content"]), occurred_at,
    )
    return form, errors, values


def company_people_and_applications(company_id):
    """Contacts and applications of a company, for the select lists."""
    db = get_db()
    contacts = db.execute(
        """
        SELECT contact_id, first_name, last_name FROM contacts WHERE company_id = ?
        ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE
        """,
        (company_id,),
    ).fetchall()
    applications = db.execute(
        """
        SELECT application_id, position_title FROM applications WHERE company_id = ?
        ORDER BY updated_at DESC
        """,
        (company_id,),
    ).fetchall()
    return contacts, applications


@bp.route("/<int:company_id>/communications", methods=("POST",))
def add_communication(company_id):
    get_company(company_id)
    form, errors, values = read_communication_form(company_id)

    if errors:
        for e in errors:
            flash(e, "error")
    else:
        db = get_db()
        db.execute(
            """
            INSERT INTO communications
                (company_id, application_id, contact_id, channel, direction,
                 subject, content, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (company_id, *values),
        )
        db.commit()
        flash(_("Eintrag gespeichert."), "success")
    return redirect(detail_url(company_id, "communication"))


@bp.route("/communications/<int:communication_id>/edit", methods=("GET", "POST"))
def edit_communication(communication_id):
    db = get_db()
    entry = db.execute("SELECT * FROM communications WHERE communication_id = ?",
                       (communication_id,)).fetchone()
    if entry is None:
        abort(404)
    company = get_company(entry["company_id"])

    if request.method == "POST":
        form, errors, values = read_communication_form(company["company_id"])
        if not errors:
            db.execute(
                """
                UPDATE communications
                SET application_id = ?, contact_id = ?, channel = ?, direction = ?,
                    subject = ?, content = ?, occurred_at = ?
                WHERE communication_id = ?
                """,
                (*values, communication_id),
            )
            db.commit()
            flash(_("Eintrag gespeichert."), "success")
            return redirect(detail_url(company["company_id"], "communication"))
        for e in errors:
            flash(e, "error")
    else:
        form = {key: entry[key] or "" for key in COMMUNICATION_FIELDS}
        # '2026-12-03 14:20:00' -> '2026-12-03T14:20' for <input type=datetime-local>
        form["occurred_at"] = entry["occurred_at"][:16].replace(" ", "T")

    contacts, applications = company_people_and_applications(company["company_id"])
    return render_template("companies/communication_form.html", company=company,
                           form=form, contacts=contacts, applications=applications)


@bp.route("/communications/<int:communication_id>/delete", methods=("POST",))
def delete_communication(communication_id):
    db = get_db()
    row = db.execute("SELECT company_id FROM communications WHERE communication_id = ?",
                     (communication_id,)).fetchone()
    if row is None:
        abort(404)
    db.execute("DELETE FROM communications WHERE communication_id = ?",
               (communication_id,))
    db.commit()
    flash(_("Eintrag gelöscht."), "success")
    return redirect(detail_url(row["company_id"], "communication"))
