# Assessment coverage

The F01–F12 requirements below map to the staff workspace, API behavior, and automated coverage. Run the suites and schema checks using the project verification commands. [Verification commands](../README.md#verification)

| Requirement | Implemented behavior | Automated coverage |
| --- | --- | --- |
| F01 · Menu and modifiers | Searchable catalog with availability, modifier and recipe links, and archive and restore actions | Catalog search, dependency checks, and historical snapshots |
| F02 · Table map | Floor plan by zone with capacity and derived table status | Table filters and the browser seating workflow |
| F03 · Reservations | Create, edit, confirm, cancel, and seat bookings with capacity and overlap checks | Booking conflicts, expiry, availability estimates, and concurrent booking |
| F04 · Guest seating | Walk-in and reservation seating, one active visit per table, and release after settlement or manual release for visits without orders | Concurrent seating, manual release, and multiple-order settlement |
| F05 · Waiter order entry | Draft lines with quantities, notes, and modifiers. Confirmation locks in the order and creates a kitchen ticket | Draft edits, order search, role handoffs, and the browser waiter workflow |
| F06 · Kitchen queue | Polled ticket board with status filters, details, and preparation timing | Staff visibility, filtering, and browser ticket details |
| F07 · Preparation status | Kitchen and order status progress together. Waiters mark ready orders served | API and browser preparation and service handoffs |
| F08 · Bill splitting | Full bills, equal splits, or whole-line allocations that preserve cents | Equal and item splits, partial payments, and browser split settlement |
| F09 · Discounts and tax | Fixed or percentage discounts and stored tax totals based on restaurant settings | Discount and payment limits, and browser discount entry |
| F10 · Simulated payments | Cash, card, and mobile payments with receipts, cash change, safe retries, and balance caps | Concurrent settlement, retry and cash receipt checks, and browser payments |
| F11 · Stock deduction | Recipe-based stock deduction at confirmation, movement history, and low-stock indicators | Insufficient-stock rollback, movement checks, and ingredient unit protection |
| F12 · Daily sales | Collections by date and method, settled order counts, average order value, and popular dishes | Mogadishu midnight, date bounds, restaurant isolation, and mobile report filters |

The backend suite also covers role restrictions, cross-restaurant access, JWT lifecycle, Django Admin scope, seed reruns, and audit rollback. [Django test suite](../backend/operations/tests.py)

The browser suite exercises the five staff roles in a desktop service workflow and checks reporting dates and audit pagination on mobile. [Playwright test suite](../frontend/e2e/service.spec.ts)

The deployment guide covers Ubuntu under WSL2, Compose, Gunicorn, Nginx, local TLS, PostgreSQL backups, and production configuration checks. [Deployment guide](deployment.md)
