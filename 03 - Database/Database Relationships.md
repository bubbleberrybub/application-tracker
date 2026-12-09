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
    
- Applications: `company_id` (Foreign Key referencing Companies)
    

### Constraints

- An application must be associated with an existing company.
    
- A company can exist without any applications.