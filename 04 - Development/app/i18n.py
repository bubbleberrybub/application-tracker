"""Translations of the interface (German, English, Russian).

How it works:
- All texts in the code are written in German and wrapped in _():
      _("Bewerbung gespeichert.")
- _() looks up the current language (from the settings) and returns the
  text from translations/en.json or translations/ru.json.
- If a text has no translation yet, the German original is shown, so a
  missing entry never breaks a page.

Texts with changing parts use placeholders:
      _("Bewerbung „%(title)s“ gelöscht.", title=...)

Some German words are the same in singular and plural ("Unternehmen" =
company / companies), but English and Russian need two words. A context
before "|" makes two different keys; German shows only the part after it:
      _("Unternehmen")           -> Companies / Компании
      _("singular|Unternehmen")  -> Company   / Компания

N_() only marks a text for translation without translating it. It is
used for texts defined once when the program starts (e.g. the status
names in labels.py): at that moment there is no request and so no
language yet. They are translated later, when shown, with _(label).

Check for missing translations:  flask --app app translations
"""

import json
import re
from pathlib import Path

import click
from flask import has_request_context
from flask.cli import with_appcontext

from .db import get_settings

# Code in the settings table -> name of the language in that language.
LANGUAGES = {"de": "Deutsch", "en": "English", "ru": "Русский"}
# Languages that can be chosen on the settings page.
AVAILABLE_LANGUAGES = ("de", "en", "ru")
DEFAULT_LANGUAGE = "de"  # the language the texts in the code are written in

TRANSLATIONS_DIR = Path(__file__).parent / "translations"
_catalogs = {}  # language -> (file time, {German text: translation})


def load_catalog(language):
    """Read translations/<language>.json.

    Kept in memory and read again only when the file has changed, so an
    edited translation shows up without restarting the server.
    """
    path = TRANSLATIONS_DIR / f"{language}.json"
    mtime = path.stat().st_mtime
    cached = _catalogs.get(language)
    if cached is None or cached[0] != mtime:
        with open(path, encoding="utf-8") as f:
            cached = _catalogs[language] = (mtime, json.load(f))
    return cached[1]


def current_language():
    """Language of the interface, from the settings; German by default."""
    if not has_request_context():
        return DEFAULT_LANGUAGE
    language = get_settings().get("language", DEFAULT_LANGUAGE)
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def gettext(text, **values):
    """Translate a German text into the current language."""
    language = current_language()
    translated = None
    if language != DEFAULT_LANGUAGE:
        translated = load_catalog(language).get(text)
    if not translated:
        translated = text.split("|", 1)[-1]  # German: drop the context
    return translated % values if values else translated


_ = gettext


def N_(text):
    """Mark a text for translation; it is translated later with _()."""
    return text


# ---------------------------------------------------------------------------
# Check: which texts have no translation?
# ---------------------------------------------------------------------------

# Finds _("...") and N_("...") in Python files and templates.
_MARKED_TEXT = re.compile(r"""\bN?_\(\s*(["'])(.+?)(?<!\\)\1""")


def marked_texts(app_dir=None):
    """All German texts wrapped in _() or N_(), with the file they are in."""
    app_dir = Path(app_dir or Path(__file__).parent)
    found = {}
    files = [*app_dir.glob("*.py"), *app_dir.glob("templates/**/*.html")]
    for path in files:
        if path.name == "i18n.py":  # its comments contain examples of _()
            continue
        for match in _MARKED_TEXT.finditer(path.read_text(encoding="utf-8")):
            found.setdefault(match.group(2), path.relative_to(app_dir).as_posix())
    return found


def missing_translations():
    """{language: [texts without translation]} plus texts no longer used."""
    texts = marked_texts()
    missing, unused = {}, {}
    for language in LANGUAGES:
        if language == DEFAULT_LANGUAGE:
            continue
        catalog = load_catalog(language)
        missing[language] = sorted(t for t in texts if not catalog.get(t))
        unused[language] = sorted(t for t in catalog if t not in texts)
    return missing, unused


@click.command("translations")
@with_appcontext
def translations_command():
    """List texts that are not translated yet (flask --app app translations)."""
    missing, unused = missing_translations()
    ok = True
    for language in missing:
        if missing[language]:
            ok = False
            click.echo(f"\n{language}.json — missing ({len(missing[language])}):")
            for text in missing[language]:
                click.echo(f'  "{text}"')
        if unused[language]:
            click.echo(f"\n{language}.json — no longer used ({len(unused[language])}):")
            for text in unused[language]:
                click.echo(f'  "{text}"')
    if ok:
        click.echo(f"All {len(marked_texts())} texts are translated.")


def init_app(app):
    """_() and the current language in every template, plus the check command."""
    app.jinja_env.globals["_"] = gettext
    app.jinja_env.globals["current_language"] = current_language
    app.cli.add_command(translations_command)
