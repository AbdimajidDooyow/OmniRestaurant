# Database relationships

Each operational table below carries a required restaurant foreign key for tenant scope. The diagram shows the ownership path and the workflow joins. Staff accounts used by the API also require restaurant membership.

```mermaid
erDiagram
    RESTAURANT o|--o{ STAFF_USER : assigns
    RESTAURANT ||--o{ DINING_TABLE : owns
    RESTAURANT ||--o{ MENU_CATEGORY : owns
    RESTAURANT ||--o{ MODIFIER : owns
    RESTAURANT ||--o{ INGREDIENT : owns
    RESTAURANT ||--o{ AUDIT_LOG : scopes
    STAFF_USER ||--o{ AUDIT_LOG : records
    DINING_TABLE ||--o{ RESERVATION : hosts
    DINING_TABLE ||--o{ GUEST_SESSION : seats
    RESERVATION o|--o| GUEST_SESSION : becomes
    MENU_CATEGORY ||--o{ MENU_ITEM : contains
    MENU_ITEM ||--o{ MENU_ITEM_MODIFIER : offers
    MODIFIER ||--o{ MENU_ITEM_MODIFIER : joins
    MENU_ITEM ||--o{ RECIPE_INGREDIENT : requires
    INGREDIENT ||--o{ RECIPE_INGREDIENT : supplies
    GUEST_SESSION ||--o{ SERVICE_ORDER : contains
    SERVICE_ORDER ||--o{ ORDER_LINE : contains
    MENU_ITEM ||--o{ ORDER_LINE : references
    ORDER_LINE ||--o{ ORDER_LINE_MODIFIER : snapshots
    MODIFIER ||--o{ ORDER_LINE_MODIFIER : references
    SERVICE_ORDER ||--o| KITCHEN_TICKET : creates
    SERVICE_ORDER ||--o{ STOCK_MOVEMENT : deducts
    INGREDIENT ||--o{ STOCK_MOVEMENT : tracks
    SERVICE_ORDER ||--o{ BILL : allocates
    BILL ||--o{ BILL_LINE : contains
    ORDER_LINE ||--o{ BILL_LINE : allocates
    BILL ||--o{ PAYMENT : receives
```

| Relation or field | Invariant |
| --- | --- |
| Reservation and table | Service checks time-window overlap and capacity under the restaurant lock. Future bookings leave the table open to current walk-ins. |
| Guest session | A partial unique constraint permits one active visit per table. A reservation can seat at most one visit. |
| Menu and recipes | Unique item–modifier and item–ingredient pairs. Order lines retain dish and modifier labels and prices. |
| Kitchen and stock | One ticket per order and at most one stock movement per order and ingredient. Stock is nonnegative. |
| Bills and payments | Bill lines preserve allocations in cents. Database checks keep paid balances in range and payments positive. Payment references are unique. Optional recorded cash tender must cover the payment, and change is derived from the two persisted amounts. |
| Audit | The record includes venue, actor, action, target and timestamp. Operational audit entries commit with their corresponding business change. |

The Django models and migrations define the schema. Order and payment timestamps remain timezone-aware. Reports convert them to Africa/Mogadishu business dates.
