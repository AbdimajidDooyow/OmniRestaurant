# OmniRestaurant — Master Development Plan

## Assessment Information

- Challenge: 18 — OmniRestaurant
- Organization: OmniTeckno
- Objective: Restaurant table service, kitchen and ordering.
- Deadline: November 28, 2026, 4:00 PM EAT.
- Required stack: React, Django REST Framework, PostgreSQL, Nginx and Linux.

<!-- ## Phase 0 — Environment Setup

- [x] Initialize React, TypeScript and Vite.
- [x] Initialize Django and Django REST Framework.
- [x] Configure Python virtual environment.
- [x] Configure PostgreSQL with Docker Compose.
- [x] Verify PostgreSQL connectivity.
- [x] Configure environment variables.
- [x] Initialize Git.
- [x] Configure .gitignore.
- [x] Create initial documentation.
- [x] Verify frontend and backend startup. -->

## Phase 1 — Authentication and Architecture

- [x] Organize Django applications by business domain.
- [x] Create Restaurant model.
- [x] Create custom User model before initial migrations.
- [x] Implement JWT login, logout and token refresh.
- [x] Implement /api/v1/auth/me/.
- [x] Implement role-based permissions.
- [x] Implement restaurant-level data isolation.
- [x] Configure CORS and CSRF.
- [x] Configure pagination, filtering and search.
- [x] Configure consistent API error responses.
- [x] Configure Swagger/OpenAPI.
- [x] Implement health endpoint.

### Required Roles

Host:
- Manage reservations.
- View table availability.
- Seat guests.

Waiter:
- View occupied tables.
- Create and edit draft orders.
- Confirm orders.
- Track preparation.
- Mark orders as served.

Kitchen Staff:
- View confirmed kitchen tickets.
- Start preparation.
- Mark tickets as ready.

Cashier:
- View payable orders.
- Generate and split bills.
- Apply authorized discounts.
- Process simulated payments.
- Complete settlement and release tables.

Manager:
- Access all operational modules within their restaurant.
- Manage menu items, modifiers and ingredients.
- Manage tables and restaurant settings.
- View sales reports and audit records.

## Phase 2 — Database Models

Implement the following entities with appropriate relationships, validation, timestamps, ownership, constraints and indexes.

### Accounts and Restaurant

- [x] Restaurant
- [x] User
- [x] AuditLog

### Table Management

- [x] Table
- [x] Reservation
- [x] GuestSession

### Menu Management

- [x] MenuCategory
- [x] MenuItem
- [x] Modifier
- [x] MenuItemModifier

### Inventory

- [x] Ingredient
- [x] RecipeIngredient
- [x] StockMovement

### Ordering and Kitchen

- [x] Order
- [x] OrderLine
- [x] OrderLineModifier
- [x] KitchenTicket

### Billing and Payments

- [x] Bill
- [x] BillLine or equivalent allocation model
- [x] Payment

### Database Tasks

- [x] Create and apply migrations.
- [x] Register useful models in Django Admin.
- [x] Implement realistic seed data.
- [x] Document entity relationships.
- [x] Verify database constraints.

## Phase 3 — Business Workflow and APIs

### F01 — Menu and Modifiers

- [x] Menu category management.
- [x] Menu item creation, viewing and editing.
- [x] Modifier management.
- [x] Prices and availability.
- [x] Search and filtering.
- [x] Link menu items to recipes.

### F02 — Table Map

- [x] Create and edit restaurant tables.
- [x] Display table numbers, capacity and status.
- [x] Show visual table layout.
- [x] Enforce table state transitions.

### F03 — Reservations

- [x] Create and edit reservations.
- [x] Search and filter reservations.
- [x] Validate guest capacity.
- [x] Prevent overlapping active reservations for the same table.
- [x] Support cancellation and seating.

### F04 — Guest Seating

- [x] Seat guests with reservations.
- [x] Seat walk-in guests.
- [x] Create active guest sessions.
- [x] Update table occupancy.
- [x] Prevent double seating.

### F05 — Waiter Order Entry

- [x] Create orders for active guest sessions.
- [x] Add menu items and modifiers.
- [x] Update quantities and notes.
- [x] Calculate totals on the backend.
- [x] Confirm draft orders.
- [x] Generate kitchen tickets.

### F06 — Kitchen Display Queue

- [x] Display confirmed orders only.
- [x] Display items, quantities, modifiers and notes.
- [x] Filter kitchen tickets by status.
- [x] Display preparation duration.
- [x] Refresh queue automatically.

### F07 — Order Preparation Status

- [x] Start preparation.
- [x] Mark tickets as ready.
- [x] Synchronize kitchen and order statuses.
- [x] Allow waiters to mark ready orders as served.
- [x] Reject invalid transitions.

### F08 — Bill Splitting

- [x] Generate bills from served orders.
- [x] Support full bill settlement.
- [x] Support equal bill splitting.
- [x] Support item-based splitting.
- [x] Preserve exact monetary totals after rounding.
- [x] Prevent duplicate billing of the same amount.

### F09 — Discounts and Tax

- [x] Configure restaurant tax rate.
- [x] Support fixed and percentage discounts.
- [x] Validate discount limits.
- [x] Calculate tax and totals on the backend.
- [x] Display subtotal, discount, tax and final amount.
- [x] Preserve historical prices and calculated totals.

### F10 — Payment Simulation

- [x] Support simulated cash, card and mobile payment.
- [x] Record payment amount, method and reference.
- [x] Support settlement of individual split bills.
- [x] Prevent duplicate payments and overpayment.
- [x] Update settlement status.
- [x] Release table only after all applicable bills are settled.

### F11 — Ingredient Stock Deduction

- [x] Manage ingredients and stock quantities.
- [x] Associate menu items with ingredient recipes.
- [x] Deduct ingredients when orders are confirmed.
- [x] Reject orders when stock is insufficient.
- [x] Prevent duplicate stock deduction.
- [x] Record stock movements.
- [x] Display low-stock indicators.

### F12 — Daily Sales Reports

- [x] Calculate daily sales from successful payments.
- [x] Display total revenue.
- [x] Display completed orders.
- [x] Display average order value.
- [x] Display popular menu items.
- [x] Display payment method breakdown.
- [x] Support date filtering.
- [x] Ensure reports reflect actual database records.

## Mandatory End-to-End Workflow

Reserve or seat guests → Take order → Confirm order → Send kitchen ticket → Prepare → Mark ready → Serve → Generate or split bill → Pay → Release table.

### State Transitions

Table:
AVAILABLE → RESERVED → OCCUPIED → AVAILABLE

Walk-in guests may transition directly from AVAILABLE to OCCUPIED.

Reservations:
PENDING → CONFIRMED → SEATED
PENDING or CONFIRMED → CANCELLED

Order:
DRAFT → CONFIRMED → PREPARING → READY → SERVED → SETTLED

Kitchen Ticket:
QUEUED → PREPARING → READY

Bill:
UNPAID → PARTIALLY_PAID → PAID

Implement these transitions as controlled backend actions. Adapt reservation and table availability logic to account for future reservations without unnecessarily blocking current seating.

### Critical Business Rules

- Kitchen sees only confirmed orders.
- Orders require an active guest session.
- Confirmed orders cannot be freely edited.
- Ingredient stock is deducted exactly once.
- Monetary calculations use Decimal.
- Bill splitting preserves the original total.
- Payments cannot exceed outstanding balances.
- Concurrent requests cannot cause double settlement.
- A table cannot be released before all applicable orders and bills are settled.
- Every protected operation enforces restaurant ownership and role permissions.

## Phase 4 — React Frontend

### Foundation

- [x] Install and configure Tailwind CSS and shadcn/ui.
- [x] Configure React Router.
- [x] Configure TanStack Query.
- [x] Implement typed API client.
- [x] Implement authentication state and token refresh.
- [x] Implement protected routes.
- [x] Implement role-based navigation.
- [x] Build reusable dashboard layout.
- [x] Build login screen.
- [x] Build reusable forms, dialogs, tables and status badges.

### Screen 1 — Host Stand

- [x] Table availability overview.
- [x] Interactive table map.
- [x] Reservation management.
- [x] Walk-in seating.
- [x] Guest session management.

### Screen 2 — Table Service

- [x] Occupied table overview.
- [x] Searchable menu.
- [x] Order cart.
- [x] Modifier selection.
- [x] Quantity and note editing.
- [x] Order confirmation.
- [x] Live preparation status.
- [x] Mark order as served.

### Screen 3 — Kitchen Display

- [x] Kitchen ticket cards.
- [x] Queued, preparing and ready columns.
- [x] Order details and preparation timer.
- [x] Start preparation and mark ready actions.
- [x] Automatic API polling.

### Screen 4 — Cashier

- [x] Payable orders.
- [x] Bill generation.
- [x] Equal and item-based bill splitting.
- [x] Discount and tax summary.
- [x] Payment method selection.
- [x] Payment confirmation.
- [x] Settlement and table release.

### Screen 5 — Menu Admin

- [x] Category management.
- [x] Menu item management.
- [x] Modifier management.
- [x] Ingredient management.
- [x] Recipe management.
- [x] Availability and low-stock indicators.

### Screen 6 — Reports

- [x] Revenue overview.
- [x] Daily sales chart.
- [x] Order statistics.
- [x] Popular menu items.
- [x] Payment breakdown.
- [x] Date filters.

### Frontend Quality

- [x] Responsive layouts.
- [x] Search and filtering.
- [x] Pagination where applicable.
- [x] Loading indicators.
- [x] Empty states.
- [x] Field-level validation.
- [x] Error and success notifications.
- [x] Confirmation dialogs.
- [x] Permission-denied handling.

## Phase 5 — Seed Data and Testing

### Seed Data

- [x] Create fictional demo restaurant.
- [x] Create five demo accounts, one per role.
- [x] Create a second restaurant for isolation testing.
- [x] Create at least 12 tables.
- [x] Create at least 5 menu categories.
- [x] Create at least 25 menu items.
- [x] Create realistic modifiers and ingredients.
- [x] Create realistic reservations and guest sessions.
- [x] Create orders across different valid statuses.
- [x] Create historical payments for sales reports.
- [x] Ensure seed data is internally consistent.
- [x] Ensure seed command can be safely rerun.
- [x] Document fictional demo credentials.

### Acceptance Tests

- [x] Authorized Host can create persistent records.
- [x] Complete restaurant workflow succeeds.
- [x] Invalid requests return useful validation errors.
- [x] Unauthorized roles cannot perform protected actions.
- [x] Users cannot access another restaurant's records.
- [x] Kitchen cannot see draft orders.
- [x] Invalid table transitions are rejected.
- [x] Duplicate stock deduction is prevented.
- [x] Insufficient stock is handled.
- [x] Bill splitting totals are correct.
- [x] Double settlement is prevented.
- [x] Search, filtering and pagination work.
- [x] Reports reflect newly settled payments.
- [x] Records persist after browser refresh.
- [x] Django system checks pass.
- [x] Backend automated tests pass.
- [x] Frontend lint passes.
- [x] TypeScript checks pass.
- [x] Frontend production build passes.
- [x] Verify the complete workflow through the UI where browser tools are available.

## Phase 6 — Local Demonstration

- [x] Ensure PostgreSQL container is running.
- [x] Apply all migrations.
- [x] Seed demonstration records.
- [x] Start Django development server.
- [x] Start React development server.
- [x] Verify frontend and backend HTTP responses.
- [x] Verify login API and database connectivity.
- [x] Provide application URL.
- [x] Provide Swagger documentation URL.
- [x] Provide Django Admin URL.
- [x] Provide credentials for all five roles.
- [x] Update README with local startup commands.
- [x] Leave development servers running for manual testing.

## Local verification — November 24, 2026

- Phases 1–6 are implemented. The local PostgreSQL container and both development servers were left running. See README.md for URLs, credentials and restart commands.
- Django system checks and migration checks passed. The initial accounts migration contains the custom User. All migrations were applied to the existing PostgreSQL database and volume.
- All 10 automated PostgreSQL tests passed, including role restrictions, foreign-tenant IDs, reservation conflicts, atomic stock deduction, equal and item-based splits, partial payments, simultaneous settlement, reporting and admin access.
- Both Chrome tests passed. A desktop test exercised all five roles from reservation through table release and verified persistence after refresh. A mobile viewport test exercised navigation, reporting dates and horizontal layout.
- Frontend lint, TypeScript checking, the Vite production build and strict OpenAPI schema validation passed. All five demo accounts authenticated. Live checks returned HTTP 200 for the frontend, PostgreSQL-backed health endpoint, Swagger and Django Admin.
- The browser workflow writes a fictional test table and settled sale to the demo database on each run. Those records are included in reports. API tests use a separate test database.
- Reports use UTC and USD. The kitchen polls every ten seconds. Higher-volume performance, other browsers and exhaustive visual review are outside this verification.

## Pre-deployment compliance audit — November 24, 2026

- Reviewed all mandatory features and roles against AGENTS.md and this checklist. The [compliance matrix](docs/compliance.md) maps the mandatory features to implementation and test evidence.
- Reports use Africa/Mogadishu business dates. PostgreSQL aggregates payments inside timezone-aware date ranges. Browser defaults use the same timezone.
- Reservations, menu administration and audit activity use server-side pagination. Active service, kitchen and cashier views use API filters. Foreign relation filters no longer distinguish another venue's ID from an absent ID. Cashiers can read served and settled orders.
- Added validation for expired reservation confirmation and amounts beyond the supported monetary range. Fixed a stale refresh response that could clear a newer browser session.
- **14 PostgreSQL tests passed.** Coverage includes permissions, tenant isolation, validation, audit writes and rollback, search, filters, pagination, stock, splits, concurrent settlement and reporting over Mogadishu midnight.
- **2 Chrome tests passed.** The desktop test covered all five roles through table release. The mobile test covered the reporting date boundary and server-paged audit activity.
- Django checks, migration consistency, strict OpenAPI validation, frontend lint, TypeScript and the Vite build passed. A fresh virtual environment, npm lockfile install, isolated Compose database, migrations and repeatable seed were verified.
- Live frontend, health, Swagger and Django Admin returned HTTP 200. The original PostgreSQL volume and working records were preserved. The browser suite used a separate database, which was removed after verification.
- [Architecture](docs/architecture.md), [ER diagram](docs/database.md), [API examples](docs/api-examples.md) and [known limitations](docs/limitations.md) are complete for this audit.

## Final quality audit — November 25, 2026

- Rechecked F01–F12 and the acceptance scenarios. Added cashier receipts, cash received and change, and safe payment retries. Added manual release for visits without orders and protected historical ingredient units.
- Reports enforce a 366-day inclusive range through today in Mogadishu at both layers. Reservation and order action rows keep their identity across refreshes.
- Eighteen Django tests and two Chrome scenarios passed on isolated PostgreSQL. Django checks, migration checks, OpenAPI validation, frontend lint, TypeScript and the production build passed.
- Applied the additive cash-tender migration to the existing local database and verified unchanged record counts and aggregate payments. The application is running locally. See the [final quality audit](docs/FINAL-QUALITY-AUDIT.md) for coverage and remaining limitations.

## Phase 7 — Production Deployment (Deferred)

Do not execute this phase until explicitly requested.

- [ ] Production Django settings.
- [ ] Backend Dockerfile.
- [ ] Frontend Dockerfile.
- [ ] Production Docker Compose.
- [ ] Gunicorn configuration.
- [ ] Nginx reverse proxy.
- [ ] HTTPS configuration.
- [ ] Ubuntu Linux deployment.
- [ ] Production database backups.
- [ ] Production health checks.
- [ ] Production security verification.

## Phase 8 — Final Submission (Deferred)

- [ ] Final UI improvements.
- [x] Final regression testing.
- [x] GitHub repository.
- [x] Complete README.
- [x] Database schema and ER diagram.
- [x] Architecture diagram.
- [x] API documentation and example requests.
- [ ] Screenshots of all six modules.
- [ ] 5–10 minute walkthrough video.
- [ ] Deployment URL if available.
- [x] Known limitations documentation.
- [ ] Final submission package.

## Definition of Done

The application must support real authentication, persistent records, all mandatory features, integrated workflows, role permissions, validation and reports.

A feature is not complete if it only displays static content or contains nonfunctional controls.

All incomplete items must remain unchecked and be documented honestly.
