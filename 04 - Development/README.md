# Application Tracker — Development

Local web application built with Flask and SQLite.

## Project Structure

```
04 - Development/
├── app/
│   ├── __init__.py      # create_app(): builds and configures the app
│   ├── db.py            # database connection, init-db command
│   ├── labels.py        # German labels for statuses/types, date format
│   ├── routes.py        # pages (URLs)
│   ├── schema.sql       # database schema
│   ├── templates/       # HTML templates (Jinja)
│   └── static/css/      # styles (dark theme)
├── instance/            # local database (not in Git, created automatically)
├── requirements.txt     # Python packages
└── README.md
```

## First Setup (once)

Open PowerShell in the `04 - Development` folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks `Activate.ps1`, run once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Run the App

```powershell
.\.venv\Scripts\Activate.ps1
flask --app app run --debug
```

Open http://127.0.0.1:5000 in the browser. Stop with `Ctrl+C`.

`--debug` reloads the app automatically when the code changes and shows
detailed error pages.

## Database

The database is created automatically on the first start:
`instance/application_tracker.sqlite`.

Start over with an empty database (**all data will be lost**):

```powershell
flask --app app init-db --reset
```
