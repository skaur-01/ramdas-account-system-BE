# Ramdas Accounting — Backend (FastAPI)

Standalone REST API for the construction-materials accounting system.
This folder is fully self-contained: it has its own `.env`, Dockerfile,
docker-compose, and Postman collection. It does **not** depend on the
frontend folder.

- **Stack:** FastAPI · SQLAlchemy 2.0 · PostgreSQL · JWT (admin / manager / staff)
- **Default port:** `8001`

---

## 1. Prerequisites

- Python **3.12**
- A reachable PostgreSQL 14+ (default expected at `localhost:5432`)
- *(Optional)* Docker & Docker Compose

---

## 2. Configure

```bash
cp .env.example .env
```

Then edit `.env` and at minimum set `DATABASE_URL` and `JWT_SECRET_KEY`.

| Variable                    | Purpose |
|-----------------------------|---------|
| `DATABASE_URL`              | SQLAlchemy URL, e.g. `postgresql+psycopg2://user:pwd@host:5432/db` |
| `JWT_SECRET_KEY`            | Token signing secret |
| `JWT_ALGORITHM`             | Default `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token TTL (default 720 = 12h) |
| `BACKEND_CORS_ORIGINS_RAW`  | Comma-separated frontend origins |
| `ADMIN_EMAIL` / `_PASSWORD` / `_FULL_NAME` | Bootstrap admin (created by seed) |
| `ENVIRONMENT`, `LOG_LEVEL`  | Misc |

---

## 3. Run natively

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

python -m app.seed                                          # tables + admin + sample data
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Endpoints:

- API base: <http://localhost:8001/api/v1>
- Health: <http://localhost:8001/health>
- Swagger: <http://localhost:8001/docs>
- ReDoc: <http://localhost:8001/redoc>

Default seeded login: `admin@ramdas.com` / `Admin@12345`

---

## 4. Run with Docker

Spins up Postgres + FastAPI in two containers, no external DB needed:

```bash
docker compose up -d --build
docker compose logs -f
docker compose down                # stop
```

---

## 5. Folder layout

```
backend/
├── Dockerfile
├── docker-compose.yml             # standalone backend + db
├── requirements.txt
├── .env / .env.example
├── postman_collection.json
└── app/
    ├── main.py                    # FastAPI factory
    ├── seed.py                    # idempotent seed
    ├── core/                      # config, database, security, deps, logging
    ├── models/                    # SQLAlchemy ORM (13 tables)
    ├── schemas/                   # Pydantic v2
    ├── repositories/              # data access layer
    ├── services/                  # business logic (sales, purchases, auth)
    ├── reports/builders.py        # daily/weekly/monthly aggregation engine
    └── api/v1/                    # routers — auth, items, sales, purchases,
                                   #          customers, suppliers, ledger,
                                   #          expenses, reports, exports
```

---

## 6. Database

All 13 tables are created via `Base.metadata.create_all()` on first boot:

`users`, `roles`, `items`, `customers`, `suppliers`,
`sales`, `sale_items`, `purchases`, `purchase_items`,
`ledger_entries`, `expenses`, `reports_cache`, `activity_logs`.

Composite indexes on `(date, customer_id)` / `(date, supplier_id)` / `(item_id, sale_id)` keep aggregation queries fast.

---

## 7. Roles

| Action                                          | Admin | Manager | Staff |
|-------------------------------------------------|:-----:|:-------:|:-----:|
| View everything                                 |   ✅  |   ✅    |  ✅   |
| Create sales / purchases / ledger / expenses    |   ✅  |   ✅    |  ✅   |
| Edit / delete items / parties / transactions    |   ✅  |   ✅    |       |
| Register users                                  |   ✅  |         |       |

---

## 8. Reports

The aggregation engine ([app/reports/builders.py](app/reports/builders.py)) produces a single `RangeReport` shape that the daily / weekly / monthly / custom endpoints all build on top of. Reports auto-adapt to newly added items because every aggregation iterates the authoritative `items` table.

```
GET /api/v1/reports/dashboard         → today + 7-day + month-to-date trends
GET /api/v1/reports/daily?day=...
GET /api/v1/reports/weekly?anchor=...
GET /api/v1/reports/monthly?year=&month=
GET /api/v1/reports/range?start=&end=
GET /api/v1/reports/profit-loss?start=&end=
GET /api/v1/exports/report.xlsx?start=&end=
GET /api/v1/exports/ledger.xlsx?start=&end=&party_name=
```

---

## 9. Postman

Import [postman_collection.json](postman_collection.json) — one example request per route, ready to use. Set `{{base_url}}` to `http://localhost:8001/api/v1` and `{{token}}` to the JWT returned by `/auth/login`.
