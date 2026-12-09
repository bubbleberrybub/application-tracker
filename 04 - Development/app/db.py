"""Database connection and setup."""

import os
import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext


def get_db():
    """Return the database connection for the current request.

    The connection is opened once per request and stored in `g`,
    Flask's per-request storage.
    """
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        # Rows behave like dicts: row["name"] instead of row[1].
        g.db.row_factory = sqlite3.Row
        # SQLite ignores foreign keys unless this is switched on
        # for every connection.
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def get_settings():
    """All settings as a dict, e.g. {'language': 'de', 'theme': 'dark', ...}.

    Read once per request and kept in `g`: every date on a page needs the
    date format, and one query is enough for all of them.
    """
    if "settings" not in g:
        rows = get_db().execute(
            "SELECT setting_key, setting_value FROM settings").fetchall()
        g.settings = {row["setting_key"]: row["setting_value"] for row in rows}
    return g.settings


def get_setting(key, default=None):
    """Read one value from the settings table, e.g. get_setting('language')."""
    return get_settings().get(key, default)


def save_settings(values):
    """Store several settings at once: {'theme': 'light', ...}."""
    db = get_db()
    # "Upsert": insert the row, or update it if the key already exists.
    db.executemany(
        """
        INSERT INTO settings (setting_key, setting_value) VALUES (?, ?)
        ON CONFLICT (setting_key) DO UPDATE SET setting_value = excluded.setting_value
        """,
        [(key, str(value)) for key, value in values.items()],
    )
    db.commit()
    g.pop("settings", None)  # the cached copy is outdated now


def close_db(e=None):
    """Close the connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create all tables from schema.sql."""
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf-8"))


def ensure_db():
    """Create the database on first start if the file does not exist yet."""
    if not os.path.exists(current_app.config["DATABASE"]):
        init_db()


@click.command("init-db")
@click.option("--reset", is_flag=True,
              help="Delete the existing database and create an empty one.")
@with_appcontext
def init_db_command(reset):
    """Create the database (flask --app app init-db)."""
    path = current_app.config["DATABASE"]
    if os.path.exists(path):
        if not reset:
            click.echo(f"Database already exists: {path}\n"
                       "Use --reset to delete it and start empty "
                       "(all data will be lost).")
            return
        close_db()
        os.remove(path)
    init_db()
    click.echo(f"Database created: {path}")


def init_app(app):
    """Register the database functions with the app."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.before_request(ensure_db)
