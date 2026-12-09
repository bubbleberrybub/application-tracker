## General Rules

- **DBMS:** SQLite. The ready-to-run SQL is in `04 - Development/app/schema.sql`.
- **Foreign keys** are disabled by default in SQLite. The application must run `PRAGMA foreign_keys = ON;` on every new connection.
- **Primary keys:** `INTEGER PRIMARY KEY AUTOINCREMENT`, named `<table>_id`.
- **Dates and times** are stored as ISO 8601 text:
  - date — `YYYY-MM-DD`
  - date and time — `YYYY-MM-DD HH:MM:SS` (local time)
  - The display format (e.g. `DD.MM.YYYY`) comes from the settings.
- **Booleans** are stored as `INTEGER`: `0` = false, `1` = true.
- **Status and type values** are stored as English codes (`submitted`, `interview`, …). The interface translates them into German, English or Russian.
- Most tables have `created_at` and `updated_at`. `updated_at` is set by the application on every change.

## Tables

| Table            | Purpose                                         |
| ---------------- | ----------------------------------------------- |
| `companies`      | Companies the user applies to                   |
| `contacts`       | Contact persons at a company                    |
| `applications`   | Applications (job, Ausbildung, Praktikum, …)    |
| `status_history` | Log of every status change of an application    |
| `communications` | Contact history: emails, calls, meetings        |
| `events`         | Calendar entries: interviews, deadlines, …      |
| `reminders`      | Reminders for events                            |
| `settings`       | Application settings (key–value)                |

---

### 1. companies

| Column        | Type    | Constraints        | Description                |
| ------------- | ------- | ------------------ | -------------------------- |
| `company_id`  | INTEGER | PK                 | Unique ID                  |
| `name`        | TEXT    | NOT NULL           | Company name               |
| `industry`    | TEXT    |                    | Industry (e.g. IT, Automotive) |
| `website`     | TEXT    |                    | Website URL                |
| `email`       | TEXT    |                    | General email              |
| `phone`       | TEXT    |                    | General phone number       |
| `street`      | TEXT    |                    | Street and house number    |
| `postal_code` | TEXT    |                    | Postal code (PLZ)          |
| `city`        | TEXT    |                    | City                       |
| `country`     | TEXT    |                    | Country                    |
| `notes`       | TEXT    |                    | Free notes                 |
| `created_at`  | TEXT    | NOT NULL, default now | Created              |
| `updated_at`  | TEXT    | NOT NULL, default now | Last changed         |

### 2. contacts

| Column        | Type    | Constraints              | Description            |
| ------------- | ------- | ------------------------ | ---------------------- |
| `contact_id`  | INTEGER | PK                       | Unique ID              |
| `company_id`  | INTEGER | FK → companies, NOT NULL | Company                |
| `first_name`  | TEXT    |                          | First name             |
| `last_name`   | TEXT    | NOT NULL                 | Last name              |
| `position`    | TEXT    |                          | Job title (e.g. HR Recruiter) |
| `email`       | TEXT    |                          | Email                  |
| `phone`       | TEXT    |                          | Phone                  |
| `notes`       | TEXT    |                          | Notes                  |
| `created_at`  | TEXT    | NOT NULL, default now    | Created                |
| `updated_at`  | TEXT    | NOT NULL, default now    | Last changed           |

### 3. applications

| Column             | Type    | Constraints                    | Description                    |
| ------------------ | ------- | ------------------------------ | ------------------------------ |
| `application_id`   | INTEGER | PK                             | Unique ID                      |
| `company_id`       | INTEGER | FK → companies, NOT NULL       | Company                        |
| `contact_id`       | INTEGER | FK → contacts, nullable        | Main contact person            |
| `position_title`   | TEXT    | NOT NULL                       | Position (e.g. Fachinformatiker AE) |
| `application_type` | TEXT    | NOT NULL, default `job`        | See values below               |
| `status`           | TEXT    | NOT NULL, default `draft`      | See values below               |
| `applied_date`     | TEXT    |                                | Date the application was sent  |
| `source`           | TEXT    |                                | Where found (StepStone, website, …) |
| `job_url`          | TEXT    |                                | Link to the job posting        |
| `location`         | TEXT    |                                | Place of work                  |
| `start_date`       | TEXT    |                                | Planned start date             |
| `notes`            | TEXT    |                                | Notes                          |
| `created_at`       | TEXT    | NOT NULL, default now          | Created                        |
| `updated_at`       | TEXT    | NOT NULL, default now          | Last changed                   |

**`application_type` values:**

| Code              | DE              | EN               | RU            |
| ----------------- | --------------- | ---------------- | ------------- |
| `job`             | Stelle          | Job              | Работа        |
| `apprenticeship`  | Ausbildung      | Apprenticeship   | Ausbildung    |
| `internship`      | Praktikum       | Internship       | Стажировка    |
| `working_student` | Werkstudent     | Working student  | Werkstudent   |
| `other`           | Sonstiges       | Other            | Другое        |

**`status` values:**

| Code        | DE                  | EN          | RU                 |
| ----------- | ------------------- | ----------- | ------------------ |
| `draft`     | Entwurf             | Draft       | Черновик           |
| `submitted` | Versendet           | Submitted   | Отправлено         |
| `in_review` | In Bearbeitung      | In review   | На рассмотрении    |
| `interview` | Vorstellungsgespräch| Interview   | Собеседование      |
| `offer`     | Angebot             | Offer       | Предложение        |
| `accepted`  | Angenommen          | Accepted    | Принято            |
| `rejected`  | Absage              | Rejected    | Отказ              |
| `withdrawn` | Zurückgezogen       | Withdrawn   | Отозвано           |

### 4. status_history

| Column           | Type    | Constraints                 | Description           |
| ---------------- | ------- | --------------------------- | --------------------- |
| `history_id`     | INTEGER | PK                          | Unique ID             |
| `application_id` | INTEGER | FK → applications, NOT NULL | Application           |
| `old_status`     | TEXT    |                             | Previous status (`NULL` for the first entry) |
| `new_status`     | TEXT    | NOT NULL                    | New status            |
| `changed_at`     | TEXT    | NOT NULL, default now       | Time of the change    |
| `note`           | TEXT    |                             | Optional comment      |

Filled automatically by the triggers `trg_applications_status_insert` and `trg_applications_status_update`.

### 5. communications

| Column             | Type    | Constraints                 | Description            |
| ------------------ | ------- | --------------------------- | ---------------------- |
| `communication_id` | INTEGER | PK                          | Unique ID              |
| `company_id`       | INTEGER | FK → companies, NOT NULL    | Company                |
| `application_id`   | INTEGER | FK → applications, nullable | Related application    |
| `contact_id`       | INTEGER | FK → contacts, nullable     | Contact person         |
| `channel`          | TEXT    | NOT NULL                    | `email`, `phone`, `meeting`, `video_call`, `letter`, `portal`, `other` |
| `direction`        | TEXT    | NOT NULL                    | `incoming` or `outgoing` |
| `subject`          | TEXT    |                             | Subject                |
| `content`          | TEXT    |                             | Content / summary      |
| `occurred_at`      | TEXT    | NOT NULL                    | When it happened       |
| `created_at`       | TEXT    | NOT NULL, default now       | Created                |

### 6. events

| Column           | Type    | Constraints                 | Description            |
| ---------------- | ------- | --------------------------- | ---------------------- |
| `event_id`       | INTEGER | PK                          | Unique ID              |
| `company_id`     | INTEGER | FK → companies, nullable    | Company                |
| `application_id` | INTEGER | FK → applications, nullable | Application            |
| `contact_id`     | INTEGER | FK → contacts, nullable     | Contact person         |
| `title`          | TEXT    | NOT NULL                    | Title                  |
| `event_type`     | TEXT    | NOT NULL, default `other`   | `interview`, `phone_call`, `video_call`, `meeting`, `assessment`, `deadline`, `follow_up`, `other` |
| `start_at`       | TEXT    | NOT NULL                    | Start                  |
| `end_at`         | TEXT    | ≥ `start_at`                | End                    |
| `all_day`        | INTEGER | 0/1, default 0              | All-day event          |
| `location`       | TEXT    |                             | Address or video link  |
| `description`    | TEXT    |                             | Description            |
| `created_at`     | TEXT    | NOT NULL, default now       | Created                |
| `updated_at`     | TEXT    | NOT NULL, default now       | Last changed           |

### 7. reminders

| Column        | Type    | Constraints           | Description                |
| ------------- | ------- | --------------------- | -------------------------- |
| `reminder_id` | INTEGER | PK                    | Unique ID                  |
| `event_id`    | INTEGER | FK → events, NOT NULL | Event                      |
| `remind_at`   | TEXT    | NOT NULL              | When to remind             |
| `is_sent`     | INTEGER | 0/1, default 0        | Reminder was already shown |

### 8. settings

| Column          | Type | Constraints | Description   |
| --------------- | ---- | ----------- | ------------- |
| `setting_key`   | TEXT | PK          | Setting name  |
| `setting_value` | TEXT | NOT NULL    | Setting value |

**Default values:**

| Key                        | Default      |
| -------------------------- | ------------ |
| `language`                 | `de`         |
| `date_format`              | `DD.MM.YYYY` |
| `time_format`              | `24h`        |
| `theme`                    | `dark`       |
| `notifications_enabled`    | `1`          |
| `default_reminder_minutes` | `60`         |

## Indexes

| Index                             | Table            | Columns                 | Used for                     |
| --------------------------------- | ---------------- | ----------------------- | ---------------------------- |
| `idx_companies_name`              | companies        | `name`                  | Search by company name       |
| `idx_contacts_company`            | contacts         | `company_id`            | Contacts of a company        |
| `idx_applications_company`        | applications     | `company_id`            | Applications of a company    |
| `idx_applications_status`         | applications     | `status`                | Filter by status, dashboard  |
| `idx_status_history_application`  | status_history   | `application_id`        | History of an application    |
| `idx_communications_company`      | communications   | `company_id`            | Contact history of a company |
| `idx_communications_application`  | communications   | `application_id`        | Contact history of an application |
| `idx_communications_occurred`     | communications   | `occurred_at`           | Recent activity              |
| `idx_events_start`                | events           | `start_at`              | Calendar, upcoming events    |
| `idx_events_company`              | events           | `company_id`            | Events of a company          |
| `idx_reminders_pending`           | reminders        | `is_sent`, `remind_at`  | Finding due reminders        |

## Rules Checked by the Application (not by the database)

- The contact person of an application, communication or event belongs to the same company.
- The application linked to a communication or event belongs to the same company.
- `updated_at` is refreshed on every change.
