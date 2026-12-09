## ER Diagram

The diagram is written in Mermaid and renders in Obsidian, GitHub and VS Code (with a Mermaid extension).

```mermaid
erDiagram
    companies ||--o{ applications   : "has"
    companies ||--o{ contacts       : "employs"
    companies ||--o{ communications : "has"
    companies |o--o{ events         : "linked to"

    contacts  |o--o{ applications   : "responsible for"
    contacts  |o--o{ communications : "takes part in"
    contacts  |o--o{ events         : "takes part in"

    applications ||--o{ status_history : "logs"
    applications |o--o{ communications : "relates to"
    applications |o--o{ events         : "relates to"

    events ||--o{ reminders : "has"

    companies {
        INTEGER company_id PK
        TEXT name
        TEXT industry
        TEXT website
        TEXT email
        TEXT phone
        TEXT street
        TEXT postal_code
        TEXT city
        TEXT country
        TEXT notes
        TEXT created_at
        TEXT updated_at
    }

    contacts {
        INTEGER contact_id PK
        INTEGER company_id FK
        TEXT first_name
        TEXT last_name
        TEXT position
        TEXT email
        TEXT phone
        TEXT notes
        TEXT created_at
        TEXT updated_at
    }

    applications {
        INTEGER application_id PK
        INTEGER company_id FK
        INTEGER contact_id FK "nullable"
        TEXT position_title
        TEXT application_type
        TEXT status
        TEXT applied_date
        TEXT source
        TEXT job_url
        TEXT location
        TEXT start_date
        TEXT notes
        TEXT created_at
        TEXT updated_at
    }

    status_history {
        INTEGER history_id PK
        INTEGER application_id FK
        TEXT old_status
        TEXT new_status
        TEXT changed_at
        TEXT note
    }

    communications {
        INTEGER communication_id PK
        INTEGER company_id FK
        INTEGER application_id FK "nullable"
        INTEGER contact_id FK "nullable"
        TEXT channel
        TEXT direction
        TEXT subject
        TEXT content
        TEXT occurred_at
        TEXT created_at
    }

    events {
        INTEGER event_id PK
        INTEGER company_id FK "nullable"
        INTEGER application_id FK "nullable"
        INTEGER contact_id FK "nullable"
        TEXT title
        TEXT event_type
        TEXT start_at
        TEXT end_at
        INTEGER all_day
        TEXT location
        TEXT description
        TEXT created_at
        TEXT updated_at
    }

    reminders {
        INTEGER reminder_id PK
        INTEGER event_id FK
        TEXT remind_at
        INTEGER is_sent
    }

    settings {
        TEXT setting_key PK
        TEXT setting_value
    }
```

## Legend

| Symbol   | Meaning                                       |
| -------- | --------------------------------------------- |
| `\|\|--o{` | exactly one parent — zero or more children (required link) |
| `\|o--o{`  | zero or one parent — zero or more children (optional link) |
| PK       | Primary key                                   |
| FK       | Foreign key                                   |

`settings` is not connected to other tables.
