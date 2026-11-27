# OmniRestaurant

OmniRestaurant is a restaurant operations MVP for the OmniTeckno full-stack assessment. It connects reservations and seating, waiter order entry, kitchen preparation, and cashier settlement in one PostgreSQL-backed workflow. Managers maintain the catalog and review sales and audit activity. Payments are simulated in USD.

[Local setup](#run-locally-on-windows) · [Demo accounts](#demo-accounts) · [Service walkthrough](#service-walkthrough) · [Verification](#verification) · [Project documentation](#project-documentation)

## Run locally on Windows

Install Git, Python 3.13, Node.js 22.12 or later with npm, and Docker Desktop with Compose. Run the setup commands in PowerShell from the repository root. Reuse the virtual environment and dependencies if they are already installed.

### 1. Configure and start PostgreSQL

For a fresh checkout, copy `.env.example` to `.env` and set `POSTGRES_PASSWORD` and `DJANGO_SECRET_KEY` to independently generated random values before starting Compose. Keep the original database credentials when reusing an existing PostgreSQL volume. Keep `.env` private.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Start Docker Desktop. If the Docker CLI is missing from PATH on a per-user installation, run the first two lines below.

```powershell
$dockerBin = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin'
$env:Path = "$dockerBin;$env:Path"
docker compose up -d --wait db
```

### 2. Install dependencies and start Django

```powershell
py -3.13 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r requirements.txt
Push-Location frontend
npm.cmd ci
Pop-Location

.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py seed_demo
.\backend\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

### 3. Start Vite

Open a second PowerShell terminal at the repository root.

```powershell
Set-Location frontend
npm.cmd run dev
```

| Service | Local endpoint |
| --- | --- |
| Staff workspace | [127.0.0.1:5173](http://127.0.0.1:5173/) |
| API root | [`/api/v1/`](http://127.0.0.1:8000/api/v1/) |
| PostgreSQL health check | [`/api/v1/health/`](http://127.0.0.1:8000/api/v1/health/) |
| API reference | [Swagger UI](http://127.0.0.1:8000/api/v1/docs/) · [OpenAPI schema](http://127.0.0.1:8000/api/v1/schema/) |
| Django Admin | [`/admin/`](http://127.0.0.1:8000/admin/) |

Vite proxies `/api` to Django. Development PostgreSQL binds to `127.0.0.1:5432` by default and stores data in a Compose volume.

## Demo accounts

The development seed creates five fictional accounts using `OmniDemo2026!` by default. It also creates 12 tables, 25 dishes across five categories, reservations, open visits, historical sales, and a second restaurant for isolation checks. Repeated runs preserve existing passwords and operational records.

| Role | Username | Tasks |
| --- | --- | --- |
| Host | `demo.host` | View the floor plan, manage reservations, and seat guests |
| Waiter | `demo.waiter` | Enter orders, send them to the kitchen, and mark them served |
| Kitchen staff | `demo.kitchen` | Start preparation and mark tickets ready |
| Cashier | `demo.cashier` | Apply discounts, split bills, take simulated payments, and view receipts |
| Manager | `demo.manager` | Use all six modules, manage the catalog and restaurant settings, and review reports and audit records |

The demo manager can also inspect restaurant records in Django Admin. Use the staff workspace for operational changes.

## Service walkthrough

Use the manager account for the entire walkthrough, or use separate browser profiles to stay signed in as different roles.

1. In **Host stand**, seat a walk-in with an estimated visit duration, or reserve a table for a party. For a reservation, confirm it and seat the party within its booked window.
2. In **Table service**, add dishes, quantities, modifiers, and notes to a draft. Send it to the kitchen to deduct recipe stock and queue a ticket.
3. In **Kitchen display**, start preparation and mark the ticket ready. Return to **Table service** to mark the order served.
4. In **Cashier**, create a full bill, split it equally, or assign whole order lines to separate bills. Apply a fixed or percentage discount if needed. The backend calculates tax after discount.
5. Pay each balance using simulated cash, card, or mobile payment. For cash, enter the amount received to see the change due. Open **Receipts** for payment details, or select **Include paid** to find settled bills.
6. Check the floor plan after all orders for the visit settle. The table becomes available for another visit, subject to its reservation status. In **Reports**, review recorded sales, payment methods, and audit activity.

## Verification

Run from the repository root with PostgreSQL running.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file "$env:TEMP\omni-schema.yaml"
.\.venv\Scripts\python.exe manage.py test
Pop-Location

Push-Location frontend
npm.cmd run lint
npx.cmd --no-install tsc -b
npm.cmd run build
npm.cmd run test:e2e
Pop-Location
```

Django creates a separate PostgreSQL test database. Playwright uses installed Chrome and the running development servers by default. Set `OMNI_BROWSER_CHANNEL=msedge` to use Edge. Set `OMNI_DEMO_PASSWORD` if the demo uses a different password.

> The browser workflow writes a fictional table and sale into its target database. To keep those records out of your working database, use a separate Compose project with its own environment file and PostgreSQL port. Start Django and Vite on unused ports, set `OMNI_API_TARGET` to the isolated Django URL before starting Vite, and set `OMNI_BROWSER_URL` to the isolated Vite URL before running Playwright.

## Project documentation

The frontend uses React, TypeScript, Vite, React Router, TanStack Query, Tailwind CSS, and Lucide. The backend uses Django REST Framework with JWT authentication, PostgreSQL 16, and OpenAPI via drf-spectacular.

| Guide | Contents |
| --- | --- |
| [Architecture](docs/architecture.md) | Request flow, permissions, transactions, and operational rules |
| [Database](docs/database.md) | Entity relationships and data integrity constraints |
| [API examples](docs/api-examples.md) | Executable PowerShell walkthrough and request patterns |
| [Deployment](docs/deployment.md) | Ubuntu/WSL2 production configuration, local HTTPS, backups, and verification |
| [Known limitations](docs/limitations.md) | MVP scope and verification boundaries |
| [Assessment coverage](docs/compliance.md) | F01–F12 requirements mapped to the implementation and test suites |

The documented production configuration uses Nginx, Gunicorn, and PostgreSQL on Ubuntu under WSL2. By default, its HTTPS endpoint is accessible from the host at `https://localhost:18443/` after [trusting the local CA](docs/deployment.md#trust-https-locally).
