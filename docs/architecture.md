# Application architecture

```mermaid
flowchart LR
    Staff[Host / waiter / kitchen / cashier / manager] --> UI[React, Router, TanStack Query]
    UI -->|JSON and Bearer JWT| Vite[Vite local API proxy]
    Vite --> API[Django REST Framework /api/v1]
    API --> Auth[Accounts and JWT blacklist]
    API --> Reads[Tenant-scoped queries, filters and pagination]
    API --> Writes[Validated commands and restaurant row lock]
    API --> Reports[Mogadishu date ranges and SQL aggregation]
    Reads --> DB[(PostgreSQL 16)]
    Auth --> DB
    Writes -->|Atomic state, stock, payment and audit changes| DB
    Reports --> DB
    Admin[Django Admin and Swagger UI] --> API
    Admin -->|Admin session and scoped read-only operational access| DB
    DB --- Volume[Local Compose named volume]
```

Vite proxies local browser calls to Django. DRF validates the JWT and staff role before processing protected requests. Collection queries begin with restaurant scope and apply filters before pagination. Manager admin access uses Django sessions and restaurant-scoped querysets.

Django serializes writes within each venue. Reservation overlap, seating, draft confirmation, stock deductions, billing, settlement and audit creation therefore see a consistent operational state. Ingredient rows also lock in primary-key order during deduction. Database constraints backstop unique active seating and payment references. Reporting groups payments in PostgreSQL using inclusive Mogadishu date filters and an exclusive next-day boundary.

[Database relationships](database.md) · [API examples](api-examples.md)
