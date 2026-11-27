# OmniRestaurant

A restaurant operations application for hosts, waiters, kitchen staff, cashiers and managers. React and TypeScript run on Vite. Django REST Framework stores operational records in PostgreSQL 16. Payments are simulated in USD. Report dates use Africa/Mogadishu (EAT, UTC+03:00).

## Production on Ubuntu 24.04 LTS (WSL2)

The Docker Compose deployment runs the React production build on Nginx, the Django API on Gunicorn, and PostgreSQL 16 on a persistent volume. Open [the staff workspace](https://localhost:18443/), [API documentation](https://localhost:18443/api/v1/docs/), or [Django Admin](https://localhost:18443/admin/) after trusting the local certificate. The deployment is accessible from this host.

Run these commands from the repository root in Ubuntu after the [one-time installation and TLS setup](docs/deployment.md).

```bash
# Start and wait for health checks.
bash deployment/production.sh up -d --wait --wait-timeout 120

# Shut down and retain containers and data.
bash deployment/production.sh stop

# Restart the complete stack and wait for health checks.
bash deployment/production.sh stop
bash deployment/production.sh up -d --wait --wait-timeout 120
```

The [deployment guide](docs/deployment.md) covers private demo credentials, certificate trust, environment variables, backups, and verification.

## Local access

| Service | Address |
| --- | --- |
| Staff workspace | http://127.0.0.1:5173/ |
| API root | http://127.0.0.1:8000/api/v1/ |
| Database health | http://127.0.0.1:8000/api/v1/health/ |
| Swagger UI | http://127.0.0.1:8000/api/v1/docs/ |
| OpenAPI schema | http://127.0.0.1:8000/api/v1/schema/ |
| Django Admin | http://127.0.0.1:8000/admin/ |

### Fictional demo accounts

All five fictional demo accounts use the password **OmniDemo2026!** in development and in the loopback production deployment. The seed command hashes it through Django's user manager.

| Role | Username | Workspace |
| --- | --- | --- |
| Host | demo.host | Reservations, seating and floor plan |
| Waiter | demo.waiter | Occupied tables, drafts, kitchen handoff and service |
| Kitchen staff | demo.kitchen | Preparation queue and ready tickets |
| Cashier | demo.cashier | Bill generation, discounts, splits and payments |
| Manager | demo.manager | All six modules, restaurant settings, reports and audit history |

The manager can also sign into Django Admin to inspect the restaurant's operational records. Apply operational changes in the staff workspace. Each staff account belongs to one restaurant. Harbor Kitchen is a separate fictional restaurant for isolation checks.

## Run locally on Windows

Use Git, Python 3.13, Node.js 22.12+ with npm, and Docker Desktop with Compose. Run the following from the repository root. The initialized workspace already contains its virtual environment, frontend dependencies and ignored local environment file.

For a fresh checkout, copy `.env.example` to `.env` and replace the example database password and Django secret key with independently generated random values. Run this step once, before creating the database volume. Docker and Django read the root file. Keep the original credentials when reusing the existing PostgreSQL volume.

```powershell
# Fresh checkout only. Skip if .env already exists.
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

After setting the two values in `.env`, start Docker Desktop and Compose. The PATH addition is for the per-user Docker Desktop installation on Windows. If `docker` is already on PATH, skip those two lines.

```powershell
$dockerBin = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin'
$env:Path = "$dockerBin;$env:Path"
docker desktop start
docker compose up -d --wait db
```

Install dependencies on a fresh checkout:

```powershell
py -3.13 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r requirements.txt
Push-Location frontend
npm.cmd ci
Pop-Location
```

Start Django from the repository root:

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py seed_demo
.\backend\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

Start Vite in a second terminal:

```powershell
Set-Location frontend
npm.cmd run dev
```

Vite proxies `/api` to Django. PostgreSQL binds to `127.0.0.1:5432` and uses the existing Compose volume. The seed command creates the OmniRestaurant demo with 12 tables, 25 dishes in five categories, linked modifiers and recipes, bookings, open service records, historical sales and five staff accounts. Rerunning it preserves subsequent operational changes and existing passwords.

## Demonstrate a service

1. In **Host stand**, seat a walk-in with an estimated visit duration, or enter a party size and arrival and departure times for a reservation. The picker checks the requested window and shows conflicts, capacity limits and the next estimated time that fits. Confirm the reservation and seat the party within its scheduled window.
2. In **Table service**, create an order for that guest session. Add dishes, quantities, modifiers and notes, save the draft and send it to the kitchen.
3. In **Kitchen display**, start preparation and mark the ticket ready. In **Table service**, mark the order served.
4. In **Cashier**, generate a full bill, divide it equally or assign each line to a bill number. Enter a fixed or percentage discount if applicable. The backend calculates tax after discount.
5. Pay each balance using simulated cash, card or mobile payments. For cash, enter the amount received and hand back the calculated change. Open **Receipts** from a bill to see its payment references and tender details. Use **Include paid** to find settled bills.
6. The floor plan releases the table after every order in that visit settles. Hosts can also end an active visit that has no orders. Use **Reports** to inspect revenue, payment mix and audit activity. Date filters accept up to 366 inclusive dates through today in Mogadishu.

The manager can perform the whole demonstration in one session. Separate browser profiles allow simultaneous role-specific logins.

## Retire and restore records

In **Menu admin**, use **Archive** to retire a table, category, item, ingredient, modifier, recipe entry, or option link. Use the **Record status** filter to find archived records and restore them. Archived records retain their original IDs and names. Existing service and financial records continue to refer to them.

Active visits, current or upcoming reservations, unsettled orders, and active catalog dependencies can block archiving. Resolve the dependency listed in the confirmation dialog and retry. Permanent deletion also checks historical references and ingredient stock. For recipe and option links, restore archived parent records before restoring the link.

## Data model and API

- **Accounts** contain restaurants and custom users. Staff role and restaurant membership are checked on the server. JWT login, refresh, logout and profile endpoints live under `/api/v1/auth/`. Logout blacklists the refresh token. Access tokens expire after five minutes.
- **Dining room** tables own reservations and guest sessions. A partial unique constraint allows one active session per table. Booking checks use half-open time windows, so adjacent reservations can share a boundary. A current visit with a reliable departure estimate can accept a later, non-overlapping booking. An overdue visit or a legacy walk-in without an estimate blocks bookings until staff release it. Estimates never change the actual occupied state.
- **Catalog and inventory** link menu items to categories, allowed modifiers and ingredient recipes. Confirming a draft records stock movements and creates one kitchen ticket. Order lines preserve the price, dish name and selected modifier snapshots.
- **Service and billing** connect each order to its guest session, each bill allocation to an order line and each payment to a bill. The API validates controlled transitions through `/api/v1/actions/`. Stock checks, billing and settlement run inside database transactions. A row lock on the restaurant serializes writes within that venue. Database constraints protect active sessions, payment references, bill balances and stock.
- **Reports** aggregate collected payments by Mogadishu business day and method. Completed order count, average order value and popular dishes use orders settled within the selected range. Partial payments contribute revenue on the day collected.
- Collection endpoints default to 50 records per page and accept `page_size` up to 100. Reservations, menu administration and the audit list request 10 records at a time. Supported search and filter parameters and all command payloads are documented in Swagger. Catalog deletion protects referenced history. The React workspace uses React Router, TanStack Query, Tailwind, a shadcn-style button and Lucide icons.

## Verification

From the repository root:

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend/manage.py spectacular --validate --fail-on-warn --file "$env:TEMP\omni-schema.yaml"
Push-Location backend
.\.venv\Scripts\python.exe manage.py test
Pop-Location
Push-Location frontend
npm.cmd run lint
npx.cmd --no-install tsc -b
npm.cmd run build
npm.cmd run test:e2e
Pop-Location
```

Django tests create a separate PostgreSQL test database. The Playwright test uses installed Chrome and the two running development servers. Set `OMNI_BROWSER_CHANNEL=msedge` to use Edge. The browser workflow creates a fictional table and settled sale in the database it targets. For verification independent of the working volume, use a separate Compose project, `.env` and port. Start Django and Vite on unused ports, set `OMNI_API_TARGET` before starting Vite, and set `OMNI_BROWSER_URL` before running Playwright.

## Assessment documentation

- [Architecture](docs/architecture.md)
- [Database ER diagram](docs/database.md)
- [API request examples](docs/api-examples.md)
- [Assessment compliance matrix](docs/compliance.md)
- [Known limitations](docs/limitations.md)
- [Final quality audit](TASK.md#final-quality-audit--november-25-2026)
- [Production deployment](docs/deployment.md)
- [Checklist and test results](TASK.md)
