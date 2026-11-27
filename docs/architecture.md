# Application architecture

The React staff workspace uses the versioned Django REST Framework API under `/api/v1/`. PostgreSQL 16 stores restaurant, service, inventory, and financial records.

```mermaid
flowchart LR
    Staff["Staff browser"] --> UI["React workspace"]
    UI -->|"Local API requests"| Vite["Vite proxy"]
    UI -->|"Production API requests over HTTPS"| Nginx["Nginx"]
    Vite --> API["Django REST Framework"]
    Nginx -->|"Gunicorn"| API
    API --> Reads["Restaurant-scoped queries"]
    API --> Writes["Transactional commands"]
    Reads --> DB[("PostgreSQL 16")]
    Writes --> DB
```

In production, Nginx also serves the React bundle and Django static assets. The deployment guide describes the HTTPS configuration and database roles. [Deployment guide](deployment.md)

## Authentication and access

- The API checks JWTs, staff roles, and restaurant membership on protected requests. Access tokens expire after five minutes. Logout blacklists the refresh token.
- Collections apply restaurant scope before search, filters, and pagination. Related IDs supplied in requests are checked against the same restaurant.
- Django Admin uses a separate session login. Demo managers have restaurant-scoped, read-only access to operational records.

## Service rules and transactions

| Operation | Rule |
| --- | --- |
| Reservations and seating | Booking windows include the start and exclude the end, so adjacent reservations can share a boundary. A reliably estimated visit can allow a later booking. An overdue or unestimated visit blocks prospective bookings until release. An estimate never releases a table. |
| Order and kitchen | Only drafts are editable. Confirmation deducts recipe stock and creates one kitchen ticket in the same transaction. Insufficient stock rolls back confirmation. Order status proceeds through confirmed, preparing, ready, served, and settled. |
| Billing and release | Bill generation uses Decimal arithmetic and preserves cents across splits. Payments cannot exceed the balance. A visit closes when all its orders settle. Hosts and managers can manually release active visits without orders. |
| Catalog lifecycle | Managers can archive and restore tables, categories, items, ingredients, modifiers, recipes, and option links in **Menu admin**. Archived records retain their IDs and names. Active dependencies can block archiving. Permanent deletion also checks historical references and ingredient stock. Restore archived parents before restoring a recipe or option link. |
| Reporting | Reports accept up to 366 inclusive dates through today in Africa/Mogadishu. PostgreSQL groups collected payments by local business date. Completed orders, average order value, and popular dishes use the settlement date. |

Django takes a restaurant row lock for operational writes, which serializes competing booking, stock, and settlement changes within that restaurant. Confirmation also locks affected ingredient rows in primary-key order. Operational audit entries commit with the business change.

[Database relationships](database.md) · [API request examples](api-examples.md)
