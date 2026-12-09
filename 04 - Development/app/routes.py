"""Pages of the application."""

from flask import Blueprint, render_template

from .db import get_db

bp = Blueprint("main", __name__)

# Statuses that mean "still in progress".
ACTIVE_STATUSES = ("submitted", "in_review", "interview", "offer")


@bp.route("/")
def dashboard():
    db = get_db()

    placeholders = ",".join("?" * len(ACTIVE_STATUSES))
    stats = {
        "applications": db.execute(
            "SELECT COUNT(*) FROM applications").fetchone()[0],
        "active": db.execute(
            f"SELECT COUNT(*) FROM applications WHERE status IN ({placeholders})",
            ACTIVE_STATUSES).fetchone()[0],
        "interviews": db.execute(
            "SELECT COUNT(*) FROM applications WHERE status = 'interview'"
        ).fetchone()[0],
        "companies": db.execute(
            "SELECT COUNT(*) FROM companies").fetchone()[0],
    }

    upcoming_events = db.execute(
        """
        SELECT e.title, e.event_type, e.start_at, c.name AS company_name
        FROM events e
        LEFT JOIN companies c ON c.company_id = e.company_id
        WHERE e.start_at >= datetime('now', 'localtime')
        ORDER BY e.start_at
        LIMIT 5
        """
    ).fetchall()

    recent_activity = db.execute(
        """
        SELECT h.new_status, h.changed_at, a.position_title, c.name AS company_name
        FROM status_history h
        JOIN applications a ON a.application_id = h.application_id
        JOIN companies c ON c.company_id = a.company_id
        ORDER BY h.changed_at DESC, h.history_id DESC
        LIMIT 5
        """
    ).fetchall()

    return render_template(
        "dashboard.html",
        stats=stats,
        upcoming_events=upcoming_events,
        recent_activity=recent_activity,
    )


# Pages that are not built yet. Each gets its own route so the sidebar
# links already work; the content follows in the next steps.
PLACEHOLDER_PAGES = {
    "applications": "Bewerbungen",
    "companies": "Unternehmen",
    "calendar": "Kalender",
    "settings": "Einstellungen",
}


def _placeholder(title):
    return lambda: render_template("placeholder.html", title=title)


for _endpoint, _title in PLACEHOLDER_PAGES.items():
    bp.add_url_rule(f"/{_endpoint}", _endpoint, _placeholder(_title))
