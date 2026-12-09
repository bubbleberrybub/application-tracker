## Overview

| #   | Relationship                         | Type | Foreign key                        | On delete of parent |
| --- | ------------------------------------ | ---- | ---------------------------------- | ------------------- |
| 1   | Companies → Applications             | 1:N  | `applications.company_id`          | Blocked (RESTRICT)  |
| 2   | Companies → Contacts                 | 1:N  | `contacts.company_id`              | CASCADE             |
| 3   | Contacts → Applications              | 1:N  | `applications.contact_id` (opt.)   | SET NULL            |
| 4   | Applications → Status History        | 1:N  | `status_history.application_id`    | CASCADE             |
| 5   | Companies → Communications           | 1:N  | `communications.company_id`        | CASCADE             |
| 6   | Applications → Communications        | 1:N  | `communications.application_id` (opt.) | SET NULL        |
| 7   | Contacts → Communications            | 1:N  | `communications.contact_id` (opt.) | SET NULL            |
| 8   | Companies → Events                   | 1:N  | `events.company_id` (opt.)         | CASCADE             |
| 9   | Applications → Events                | 1:N  | `events.application_id` (opt.)     | SET NULL            |
| 10  | Contacts → Events                    | 1:N  | `events.contact_id` (opt.)         | SET NULL            |
| 11  | Events → Reminders                   | 1:N  | `reminders.event_id`               | CASCADE             |

*(opt.)* — the foreign key may be `NULL`: the link is optional.

`settings` is a standalone table without relationships.

---

### 1. Companies and Applications

**Relationship Type:** One-to-Many (1:N)

One company can have multiple applications.

Each application belongs to exactly one company.

### Example

A user can submit multiple applications to Bosch, such as:

- Fachinformatiker Anwendungsentwicklung (Ausbildung)

- IT Internship (Praktikum)

### Database Implementation

- Companies: `company_id` (Primary Key)

- Applications: `application_id` (Primary Key)

- Applications: `company_id` (Foreign Key referencing Companies, `NOT NULL`)

### Constraints

- An application must be associated with an existing company.

- A company can exist without any applications.

- A company that still has applications cannot be deleted (`ON DELETE RESTRICT`). This protects the application history from accidental loss: the applications must be deleted first.

---

### 2. Companies and Contacts

**Relationship Type:** One-to-Many (1:N)

One company can have multiple contact persons.

Each contact person belongs to exactly one company.

### Example

At Bosch the user communicates with an HR recruiter and a team lead from the IT department.

### Database Implementation

- Contacts: `company_id` (Foreign Key referencing Companies, `NOT NULL`)

### Constraints

- A contact person cannot exist without a company.

- Deleting a company deletes its contact persons (`ON DELETE CASCADE`).

---

### 3. Contacts and Applications

**Relationship Type:** One-to-Many (1:N), optional

One contact person can be responsible for several applications.

An application can have one main contact person, but does not need one.

### Example

The recruiter Anna Müller is the contact person for both the Ausbildung and the Praktikum applications at Bosch.

### Database Implementation

- Applications: `contact_id` (Foreign Key referencing Contacts, may be `NULL`)

### Constraints

- Deleting a contact person keeps the application; the link is cleared (`ON DELETE SET NULL`).

- The contact person should belong to the same company as the application (checked by the application logic).

---

### 4. Applications and Status History

**Relationship Type:** One-to-Many (1:N)

One application has many status changes over time.

Each status history entry belongs to exactly one application.

### Example

Fachinformatiker AE at Bosch: `draft` → `submitted` → `interview` → `offer`.

### Database Implementation

- Status History: `application_id` (Foreign Key referencing Applications, `NOT NULL`)

- Two triggers fill this table automatically: one when an application is created, one when its `status` changes.

### Constraints

- The history cannot be edited through the interface; it is a log.

- Deleting an application deletes its history (`ON DELETE CASCADE`).

---

### 5–7. Communications (Companies, Applications, Contacts)

**Relationship Type:** One-to-Many (1:N) from each parent

Communications store the contact history: emails, phone calls, meetings, letters, portal messages.

Each communication always belongs to a company. Linking it to a specific application and contact person is optional.

### Example

- Outgoing email to Bosch with the application documents → linked to the company, the application and the recruiter.

- General phone call to a company's hotline before applying → linked to the company only.

### Database Implementation

- Communications: `company_id` (Foreign Key, `NOT NULL`)

- Communications: `application_id` (Foreign Key, may be `NULL`)

- Communications: `contact_id` (Foreign Key, may be `NULL`)

### Constraints

- Deleting a company deletes its communications (`CASCADE`).

- Deleting an application or a contact person keeps the communication; only the link is cleared (`SET NULL`).

- The linked application and contact person should belong to the same company (checked by the application logic).

---

### 8–10. Events (Companies, Applications, Contacts)

**Relationship Type:** One-to-Many (1:N) from each parent, all optional

Events are calendar entries: interviews, phone calls, assessments, deadlines, follow-ups.

An event can be linked to a company, an application and a contact person — or to nothing (for example a personal task "Update CV").

### Example

Interview at Bosch on 15.12. at 10:00 with the team lead → linked to all three.

### Database Implementation

- Events: `company_id`, `application_id`, `contact_id` (Foreign Keys, all may be `NULL`)

### Constraints

- Deleting a company deletes its events (`CASCADE`).

- Deleting an application or a contact person keeps the event; the link is cleared (`SET NULL`).

- `end_at` cannot be earlier than `start_at`.

---

### 11. Events and Reminders

**Relationship Type:** One-to-Many (1:N)

One event can have several reminders (for example one day before and one hour before).

Each reminder belongs to exactly one event.

### Database Implementation

- Reminders: `event_id` (Foreign Key referencing Events, `NOT NULL`)

### Constraints

- Deleting an event deletes its reminders (`CASCADE`).

- `is_sent` marks a reminder that has already been shown, so it is not shown twice.
