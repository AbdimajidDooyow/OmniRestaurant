# OmniRestaurant

OmniRestaurant is a full-stack restaurant operations MVP that connects reservations, seating, waiter orders, kitchen preparation, billing, payments, inventory, and reporting in one PostgreSQL-backed workflow.

### Tech Stack

<p align="left">
  <img src="https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB" />
  <img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" />
  <img src="https://img.shields.io/badge/Django-092E20?style=flat-square&logo=django&logoColor=white" />
  <img src="https://img.shields.io/badge/Django_REST-ff1709?style=flat-square&logo=django&logoColor=white" />
  <img src="https://img.shields.io/badge/PostgreSQL_16-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
  <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" />
  <img src="https://img.shields.io/badge/Nginx-009639?style=flat-square&logo=nginx&logoColor=white" />
  <img src="https://img.shields.io/badge/Gunicorn-499848?style=flat-square&logo=gunicorn&logoColor=white" />
  <img src="https://img.shields.io/badge/Ubuntu_24.04-E95420?style=flat-square&logo=ubuntu&logoColor=white" />
</p>

---

## Main Features

- Reservations and walk-in seating
- Table availability and occupancy
- Waiter order entry
- Kitchen preparation queue
- Bill generation and splitting
- Discounts and tax
- Simulated cash, card, and mobile payments
- Ingredient stock deduction
- Sales reports and audit activity
- Role-based access for Host, Waiter, Kitchen Staff, Cashier, and Manager

---

## Demo Accounts

| Role | Username | Main Responsibility |
|---|---|---|
| Host | `demo.host` | Manages reservations, walk-in guests, seating, and table availability |
| Waiter | `demo.waiter` | Creates orders, adds items/modifiers, sends orders to the kitchen, and marks them served |
| Kitchen Staff | `demo.kitchen` | Views confirmed kitchen tickets, starts preparation, and marks orders ready |
| Cashier | `demo.cashier` | Creates bills, applies discounts, splits bills, records simulated payments, and views receipts |
| Manager | `demo.manager` | Accesses all modules, manages menu/catalog data, reviews reports, and monitors audit activity |



## Service Workflow

```text
Reservation / Walk-in
→ Seating
→ Order
→ Kitchen
→ Preparation
→ Serve
→ Bill
→ Split
→ Payment
→ Table Release
→ Reports
```

---

## Local Development

Requirements:

- Git
- Python 3.13
- Node.js 22.12+
- Docker Desktop
- Docker Compose

### 1. Environment

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set private values for:

```text
POSTGRES_PASSWORD
DJANGO_SECRET_KEY
```

### 2. Start PostgreSQL

```powershell
docker compose up -d --wait db
```

### 3. Backend

```powershell
py -3.13 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py seed_demo
.\backend\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

### 4. Frontend

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

### Development URLs

| Service | URL |
|---|---|
| App | `http://127.0.0.1:5173/` |
| API | `http://127.0.0.1:8000/api/v1/` |
| Health | `http://127.0.0.1:8000/api/v1/health/` |
| Swagger | `http://127.0.0.1:8000/api/v1/docs/` |
| Admin | `http://127.0.0.1:8000/admin/` |

---

## Production Deployment

Production runs on Ubuntu 24.04 using:

```text
Browser
→ HTTPS / Nginx
→ Gunicorn
→ Django REST API
→ PostgreSQL
```

Local production URL:

```text
https://localhost:18443/
```

Start:

```bash
bash deployment/production.sh up -d --wait --wait-timeout 120
```

Stop:

```bash
bash deployment/production.sh stop
```

Full production setup:

[`docs/deployment.md`](docs/deployment.md)

---

## Verification

Backend:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate --check
.\.venv\Scripts\python.exe manage.py test
Pop-Location
```

Frontend:

```powershell
Push-Location frontend
npm.cmd run lint
npx.cmd --no-install tsc -b
npm.cmd run build
npm.cmd run test:e2e
Pop-Location
```

---

## Documentation

| Guide | Description |
|---|---|
| [`architecture.md`](docs/architecture.md) | Architecture and permissions |
| [`database.md`](docs/database.md) | Database model and constraints |
| [`api-examples.md`](docs/api-examples.md) | API request examples |
| [`deployment.md`](docs/deployment.md) | Linux production deployment |
| [`limitations.md`](docs/limitations.md) | Known limitations |
| [`compliance.md`](docs/compliance.md) | Feature coverage |

---

## Notes

- Payments are simulated.
- Demo data is fictional.

---

**Author:** Abdimajid Abdullahi  
