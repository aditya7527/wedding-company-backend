# Organization Management Service (FastAPI + MongoDB)

Production-ready assignment implementation for dynamic organization collections with FastAPI and MongoDB (Motor).

## Features
- Master DB stores organizations and admin users (bcrypt hashed).
- Dynamic per-organization collections (`org_<name>`) created and migrated on rename.
- JWT (HS256) auth with short expiry; protected update/delete.
- Validation with Pydantic, unique constraints to prevent races.
- Dockerized (app + Mongo), pytest integration tests, GitHub Actions CI, Postman collection, migration helper script.

## Architecture (ASCII)
```
Client --> FastAPI (routers) --> Services --> Mongo (master DB)
                   |                |
                   |                --> org_<name> collections (per tenant)
                   --> Security (JWT, bcrypt)
```

## Quickstart (Docker)
```bash
cp .env.example .env
docker-compose up --build
# API at http://localhost:8000 (docs at /docs)
```

Local (requires Mongo running on localhost:27017):
```bash
python -m venv .venv && source .venv/bin/activate  # or .venv\\Scripts\\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Environment
- `MONGO_URI` (e.g., `mongodb://mongo:27017`)
- `MASTER_DB` (e.g., `org_master_db`)
- `JWT_SECRET` (rotate regularly; redeploy tokens invalidated on change)
- `JWT_ALGORITHM` (HS256)
- `ACCESS_TOKEN_EXPIRE_MINUTES` (default 60)

## API Endpoints (v1)
- `POST /api/v1/org/create` — create org + admin + collection.
- `GET /api/v1/org/get?organization_name=acme` — fetch metadata.
- `PUT /api/v1/org/update` — rename/org updates (auth).
- `DELETE /api/v1/org/delete` — remove org + collections (auth).
- `POST /api/v1/admin/login` — admin JWT login.

### Curl examples
```bash
curl -X POST http://localhost:8000/api/v1/org/create \
  -H "Content-Type: application/json" \
  -d '{"organization_name":"acme","email":"admin@acme.com","password":"StrongPass123!"}'

curl -X POST http://localhost:8000/api/v1/admin/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@acme.com","password":"StrongPass123!"}'

curl "http://localhost:8000/api/v1/org/get?organization_name=acme"

curl -X PUT http://localhost:8000/api/v1/org/update \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"organization_name":"acme-new","password":"NewPass123!"}'

curl -X DELETE http://localhost:8000/api/v1/org/delete \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"organization_name":"acme-new"}'
```

## Tests
Mongo is required (CI uses a Mongo service). Run locally:
```bash
export MONGO_URI=mongodb://localhost:27017
export MASTER_DB=test_org_master_db
export JWT_SECRET=testsecret
pytest
```
`make test` also available.

## Scripts
- `scripts/migrate_org_name.py` — manual rename/migration:
  ```bash
  python scripts/migrate_org_name.py --old acme --new acme-new --keep-old
  ```
- `scripts/seed_sample.py` — insert sample data into an org collection:
  ```bash
  python scripts/seed_sample.py --org acme --data '{"welcome": true, "ts": "2024-01-01"}'
  ```

## Design Notes & Trade-offs
- **Multi-tenancy via collections**: simple isolation and migration, but many collections may strain Mongo metadata for very large tenant counts. Alternatives: separate DB per tenant (stronger isolation, heavier infra) or shared collections with `tenant_id` (fewer collections, requires strict query filters).
- **Uniqueness**: normalized fields and unique indexes prevent race duplicates.
- **Auth**: JWT short TTL; rotate `JWT_SECRET` to invalidate tokens. Could add refresh tokens for long sessions.
- **Security**: bcrypt hashing, validation regex for org names. Add real rate limiting with a gateway or `slowapi` in production (not enabled to keep deps light).
- **Migrations**: simple copy-and-drop strategy; for very large collections consider chunked cursor + `insert_many` batches or Mongo `renameCollection`.

## Repo Contents
- `app/` FastAPI app (config, db, security, services, routes, models).
- `tests/` pytest integration flow.
- `docs/postman_collection.json` Postman collection.
- `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `.env.example`.
- `scripts/` helper migration script.

## Time & Assumptions
- Implementation + docs + tests: ~4 hours.
- Assumes Mongo 6+, JWT secret provided, small/medium tenant data sizes for migrations.

