"""Application Tracker — Flask application factory."""

import os

from flask import Flask


def create_app(test_config=None):
    """Create and configure the Flask application.

    Called automatically by `flask --app app run`.
    """
    # instance_relative_config: settings and the database live in the
    # "instance" folder next to the "app" package. That folder is not in Git.
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        # Only for local development. Change it if the app is ever put online.
        SECRET_KEY="dev",
        DATABASE=os.path.join(app.instance_path, "application_tracker.sqlite"),
        # Largest request Flask accepts (a restored backup is the only upload).
        MAX_CONTENT_LENGTH=64 * 1024 * 1024,
    )

    if test_config is None:
        # Optional local overrides: instance/config.py
        app.config.from_pyfile("config.py", silent=True)
        # Environment variables FLASK_<NAME> override settings,
        # e.g. FLASK_DATABASE for a separate test database.
        app.config.from_prefixed_env()
    else:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    from . import db
    db.init_app(app)

    from . import i18n
    i18n.init_app(app)

    from . import labels
    labels.init_app(app)

    from . import routes
    app.register_blueprint(routes.bp)

    from . import applications
    app.register_blueprint(applications.bp)

    from . import companies
    app.register_blueprint(companies.bp)

    from . import events
    app.register_blueprint(events.bp)

    from . import settings
    app.register_blueprint(settings.bp)

    return app
