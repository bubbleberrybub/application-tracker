-- Application Tracker — database schema (SQLite)
-- Version 1.0
--
-- Notes:
--   * Foreign keys are OFF by default in SQLite. The application must run
--     "PRAGMA foreign_keys = ON;" on every new connection.
--   * Dates and times are stored as ISO 8601 TEXT:
--       date      -> 'YYYY-MM-DD'
--       datetime  -> 'YYYY-MM-DD HH:MM:SS' (local time)
--   * Booleans are stored as INTEGER (0 = false, 1 = true).
--   * Status and type values are stored as English codes. The interface
--     translates them into German, English or Russian.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- 1. Companies
-- ---------------------------------------------------------------------------
CREATE TABLE companies (
    company_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    industry     TEXT,
    website      TEXT,
    email        TEXT,
    phone        TEXT,
    street       TEXT,
    postal_code  TEXT,
    city         TEXT,
    country      TEXT,
    notes        TEXT,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX idx_companies_name ON companies (name);

-- ---------------------------------------------------------------------------
-- 2. Contacts (contact persons at a company)
-- ---------------------------------------------------------------------------
CREATE TABLE contacts (
    contact_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id   INTEGER NOT NULL,
    first_name   TEXT,
    last_name    TEXT    NOT NULL,
    position     TEXT,
    email        TEXT,
    phone        TEXT,
    notes        TEXT,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (company_id) REFERENCES companies (company_id) ON DELETE CASCADE
);

CREATE INDEX idx_contacts_company ON contacts (company_id);

-- ---------------------------------------------------------------------------
-- 3. Applications
-- ---------------------------------------------------------------------------
CREATE TABLE applications (
    application_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id        INTEGER NOT NULL,
    contact_id        INTEGER,
    position_title    TEXT    NOT NULL,
    application_type  TEXT    NOT NULL DEFAULT 'job'
        CHECK (application_type IN ('job', 'apprenticeship', 'internship',
                                    'working_student', 'other')),
    status            TEXT    NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'submitted', 'in_review', 'interview',
                          'offer', 'accepted', 'rejected', 'withdrawn')),
    applied_date      TEXT,
    source            TEXT,
    job_url           TEXT,
    location          TEXT,
    start_date        TEXT,
    notes             TEXT,
    created_at        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (company_id) REFERENCES companies (company_id) ON DELETE RESTRICT,
    FOREIGN KEY (contact_id) REFERENCES contacts  (contact_id) ON DELETE SET NULL
);

CREATE INDEX idx_applications_company ON applications (company_id);
CREATE INDEX idx_applications_status  ON applications (status);

-- ---------------------------------------------------------------------------
-- 4. Status history (every status change of an application)
-- ---------------------------------------------------------------------------
CREATE TABLE status_history (
    history_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id  INTEGER NOT NULL,
    old_status      TEXT,
    new_status      TEXT    NOT NULL,
    changed_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    note            TEXT,
    FOREIGN KEY (application_id) REFERENCES applications (application_id) ON DELETE CASCADE
);

CREATE INDEX idx_status_history_application ON status_history (application_id);

-- Record the initial status and every later change automatically.
CREATE TRIGGER trg_applications_status_insert
AFTER INSERT ON applications
BEGIN
    INSERT INTO status_history (application_id, old_status, new_status)
    VALUES (NEW.application_id, NULL, NEW.status);
END;

CREATE TRIGGER trg_applications_status_update
AFTER UPDATE OF status ON applications
WHEN OLD.status IS NOT NEW.status
BEGIN
    INSERT INTO status_history (application_id, old_status, new_status)
    VALUES (NEW.application_id, OLD.status, NEW.status);
END;

-- ---------------------------------------------------------------------------
-- 5. Communications (contact history: emails, calls, meetings, ...)
-- ---------------------------------------------------------------------------
CREATE TABLE communications (
    communication_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id        INTEGER NOT NULL,
    application_id    INTEGER,
    contact_id        INTEGER,
    channel           TEXT    NOT NULL
        CHECK (channel IN ('email', 'phone', 'meeting', 'video_call',
                           'letter', 'portal', 'other')),
    direction         TEXT    NOT NULL
        CHECK (direction IN ('incoming', 'outgoing')),
    subject           TEXT,
    content           TEXT,
    occurred_at       TEXT    NOT NULL,
    created_at        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (company_id)     REFERENCES companies    (company_id)     ON DELETE CASCADE,
    FOREIGN KEY (application_id) REFERENCES applications (application_id) ON DELETE SET NULL,
    FOREIGN KEY (contact_id)     REFERENCES contacts     (contact_id)     ON DELETE SET NULL
);

CREATE INDEX idx_communications_company     ON communications (company_id);
CREATE INDEX idx_communications_application ON communications (application_id);
CREATE INDEX idx_communications_occurred    ON communications (occurred_at);

-- ---------------------------------------------------------------------------
-- 6. Events (calendar)
-- ---------------------------------------------------------------------------
CREATE TABLE events (
    event_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id      INTEGER,
    application_id  INTEGER,
    contact_id      INTEGER,
    title           TEXT    NOT NULL,
    event_type      TEXT    NOT NULL DEFAULT 'other'
        CHECK (event_type IN ('interview', 'phone_call', 'video_call', 'meeting',
                              'assessment', 'deadline', 'follow_up', 'other')),
    start_at        TEXT    NOT NULL,
    end_at          TEXT,
    all_day         INTEGER NOT NULL DEFAULT 0 CHECK (all_day IN (0, 1)),
    location        TEXT,
    description     TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK (end_at IS NULL OR end_at >= start_at),
    FOREIGN KEY (company_id)     REFERENCES companies    (company_id)     ON DELETE CASCADE,
    FOREIGN KEY (application_id) REFERENCES applications (application_id) ON DELETE SET NULL,
    FOREIGN KEY (contact_id)     REFERENCES contacts     (contact_id)     ON DELETE SET NULL
);

CREATE INDEX idx_events_start   ON events (start_at);
CREATE INDEX idx_events_company ON events (company_id);

-- ---------------------------------------------------------------------------
-- 7. Reminders (one event can have several reminders)
-- ---------------------------------------------------------------------------
CREATE TABLE reminders (
    reminder_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id     INTEGER NOT NULL,
    remind_at    TEXT    NOT NULL,
    is_sent      INTEGER NOT NULL DEFAULT 0 CHECK (is_sent IN (0, 1)),
    FOREIGN KEY (event_id) REFERENCES events (event_id) ON DELETE CASCADE
);

CREATE INDEX idx_reminders_pending ON reminders (is_sent, remind_at);

-- ---------------------------------------------------------------------------
-- 8. Settings (key-value store, one row per setting)
-- ---------------------------------------------------------------------------
CREATE TABLE settings (
    setting_key    TEXT PRIMARY KEY,
    setting_value  TEXT NOT NULL
);

INSERT INTO settings (setting_key, setting_value) VALUES
    ('language',              'de'),
    ('date_format',           'DD.MM.YYYY'),
    ('time_format',           '24h'),
    ('theme',                 'dark'),
    ('notifications_enabled', '1'),
    ('default_reminder_minutes', '60');
