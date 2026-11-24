# Assessment compliance matrix

Scope is the local application and pre-deployment audit. Test evidence from the audited run is recorded in [TASK.md](../TASK.md).

| Requirement | Implementation and verification |
| --- | --- |
| Phase 1 · Authentication and architecture | Custom staff model with tenant membership, JWT lifecycle and role guards. Backend tests cover login, refresh, blacklist, denial and ownership. Django Admin has separate permissions. Health and OpenAPI validation are included in the audit. |
| Phase 2 · Models and persistence | PostgreSQL migrations, seed and tenant-scoped admin. See the [ER diagram](database.md). Fresh Compose database verification exercises migration and repeatable seeding. |
| F01 · Menu and modifiers | Catalog CRUD, availability, linked modifiers/recipes, database-side name and relationship search. Catalog and foreign-key tests. |
| F02 · Table map | Capacity and zone management, derived status, restaurant-scoped floor plan and status/zone filtering. Backend filter and browser seating tests. |
| F03 · Reservations | Creation, edit, confirmation, cancellation and seating, with overlap, party and time checks. Backend conflict and expiry tests, browser reservation workflow. |
| F04 · Seating | Walk-in and reservation actions, active visit uniqueness and automatic release. Backend transition and multiple-order release tests. |
| F05 · Order entry | Draft edits, quantity, notes and modifiers, Decimal pricing, active visit, snapshots and transactional confirmation. Backend pricing/inventory and browser waiter workflow. |
| F06 · Kitchen queue | Status filters and polling, kitchen ticket detail and preparation timer. Backend kitchen visibility test and browser handoff. |
| F07 · Preparation | Synchronized order/ticket progression, served action and rejected invalid transitions. Backend and browser workflow. |
| F08 · Splits | Full/equal/item allocation, exact cents and duplicate billing guard. Backend allocation tests and browser equal split. |
| F09 · Discounts and tax | Manager tax setting, authorized fixed/percentage discounts and persisted totals. Backend discount and settings tests. |
| F10 · Simulated payments | Cash/card/mobile, split and partial payments, unique references, balance cap and atomic release. Backend concurrent-payment test and browser split settlement. |
| F11 · Inventory | Recipe-based deduction, insufficient-stock rollback, unique stock movement and low-stock badge. Backend inventory tests. |
| F12 · Daily sales | SQL payment aggregation, completed orders, average value, popular dishes and methods. Backend midnight/tenant regression and mobile browser date filters. |
| Phase 4 · Six staff modules | Role-specific navigation, protected API, operational forms, status indicators and server-paged tables. Lint, TypeScript and production build, desktop and mobile browser tests. |
| Phase 5–6 · Demo and verification | Fictional staff accounts, second tenant, tables, dishes and history. Fresh install, migrations, repeatable seed and live checks. |
| Audit records | Manager-scoped search/page access with committed actor/action/target records. Regression test verifies rollback leaves no duplicate audit entry. |
| Documentation | [Architecture](architecture.md), [ER diagram](database.md), [API examples](api-examples.md), [limitations](limitations.md) and [local setup](../README.md). |
| Phase 7 and remaining Phase 8 | Deployment, final submission materials and the remaining checklist items are deferred. |
