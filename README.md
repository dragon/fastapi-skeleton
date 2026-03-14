# FastAPI Skeleton

A production-ready **FastAPI** application skeleton with async SQLAlchemy, JWT authentication, Pydantic v2 schemas, Alembic migrations, and a full pytest test suite.

---

## Table of Contents

- [Features](#features)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Quick Start](#quick-start)
- [Environment Variables](#environment-variables)
- [Running the Application](#running-the-application)
- [API Overview](#api-overview)
- [Database Migrations (Alembic)](#database-migrations-alembic)
- [Running Tests](#running-tests)
- [Architecture Decisions](#architecture-decisions)
- [Security Notes](#security-notes)
- [License](#license)

---

## Features

| Feature | Details |
|---|---|
| **Framework** | [FastAPI](https://fastapi.tiangolo.com/) with full async support |
| **ORM** | [SQLAlchemy 2.x](https://docs.sqlalchemy.org/) async engine + `asyncpg` |
| **Migrations** | [Alembic](https://alembic.sqlalchemy.org/) with async env |
| **Validation** | [Pydantic v2](https://docs.pydantic.dev/latest/) schemas |
| **Auth** | OAuth2 Password Flow · JWT (HS256) · bcrypt password hashing |
| **Middleware** | CORS · GZip compression |
| **Testing** | pytest · pytest-asyncio · in-memory SQLite (no Postgres needed) |
| **Config** | `pydantic-settings` – reads from `.env` with full type safety |
| **API Versioning** | All routes live under `/api/v1/` |

---

## Project Structure

```
.
├── app/
│   ├── api/
│   │   ├── dependencies.py       # Reusable FastAPI Depends (auth, pagination, service)
│   │   └── v1/
│   │       ├── auth.py           # POST /auth/login, /register, /logout, /refresh
│   │       ├── users.py          # Full CRUD for /users/ + /users/me
│   │       └── router.py         # Aggregates all v1 routers under /api/v1
│   ├── core/
│   │   ├── config.py             # Pydantic Settings – loads .env
│   │   ├── database.py           # Async SQLAlchemy engine, session, Base
│   │   └── security.py           # JWT helpers + bcrypt password utils
│   ├── models/
│   │   └── user.py               # SQLAlchemy ORM model for User
│   ├── schemas/
│   │   └── user.py               # Pydantic v2 request / response schemas
│   ├── services/
│   │   └── user_service.py       # Business logic layer (CRUD + auth)
│   └── main.py                   # Application factory + lifespan + middleware
├── alembic/
│   ├── versions/                 # Auto-generated migration scripts go here
│   ├── env.py                    # Async-aware Alembic environment
│   └── script.py.mako            # Migration file template
├── tests/
│   ├── conftest.py               # Fixtures: DB, app, client, users, auth headers
│   ├── test_auth.py              # Auth endpoint tests (register, login, refresh…)
│   └── test_users.py             # User CRUD endpoint tests
├── .env                          # Local environment variables (git-ignored)
├── .env.example                  # Template – safe to commit
├── .gitignore
├── alembic.ini                   # Alembic configuration
├── pytest.ini                    # pytest configuration
├── requirements.txt              # Python dependencies
└── run.py                        # Convenience Uvicorn entry point
```

---

## Requirements

- Python **3.11+**
- PostgreSQL **14+** (for production; tests use in-memory SQLite)

---

## Quick Start

### 1. Clone / copy the project

```bash
cd "test fastapi"
```

### 2. Create and activate a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **Tests only?** Add `aiosqlite` for the in-memory SQLite driver:
> ```bash
> pip install aiosqlite
> ```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and at minimum update:

| Variable | What to change |
|---|---|
| `SECRET_KEY` | A long random string (≥ 32 chars). Generate with `openssl rand -hex 32`. |
| `DATABASE_URL` | Your PostgreSQL connection string. |

### 5. Run database migrations

```bash
alembic upgrade head
```

### 6. Start the server

```bash
python run.py
# or directly:
uvicorn app.main:app --reload
```

Open **http://localhost:8000/docs** to explore the interactive Swagger UI.

---

## Environment Variables

All variables are read from `.env` via `pydantic-settings`.

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `FastAPI Skeleton` | Name shown in OpenAPI docs |
| `APP_VERSION` | `0.1.0` | Version shown in OpenAPI docs |
| `APP_DEBUG` | `True` | Enables reload, SQL echo, Swagger UI |
| `SECRET_KEY` | *(placeholder)* | HMAC secret for JWT signing |
| `ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT lifetime in minutes |
| `HOST` | `0.0.0.0` | Bind address for Uvicorn |
| `PORT` | `8000` | Bind port for Uvicorn |
| `DATABASE_URL` | *(postgres placeholder)* | Async SQLAlchemy connection string |
| `ALLOWED_ORIGINS` | `[]` | JSON array of allowed CORS origins |

> **Production tip:** Set `APP_DEBUG=False` to hide Swagger UI, ReDoc, and raw exception tracebacks.

---

## Running the Application

### Development (with auto-reload)

```bash
python run.py
```

### Production (with Gunicorn + Uvicorn workers)

```bash
pip install gunicorn
gunicorn app.main:app \
  -k uvicorn.workers.UvicornWorker \
  --workers 4 \
  --bind 0.0.0.0:8000
```

### Docker (example)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## API Overview

Base URL: `http://localhost:8000`

### Health

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | ✗ | Liveness probe – returns `{"status":"ok"}` |

### Auth — `/api/v1/auth`

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/register` | ✗ | Register a new user account |
| `POST` | `/auth/login` | ✗ | Exchange credentials for a JWT (OAuth2 form) |
| `POST` | `/auth/logout` | ✗ | Stateless logout hint to the client |
| `POST` | `/auth/refresh` | Bearer | Issue a new token without re-entering credentials |

#### Example – Register

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "alice@example.com",
    "username": "alice",
    "full_name": "Alice Smith",
    "password": "MySecret1"
  }'
```

#### Example – Login

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=alice@example.com&password=MySecret1"
```

Response:
```json
{
  "access_token": "<JWT>",
  "token_type": "bearer"
}
```

### Users — `/api/v1/users`

| Method | Path | Auth | Role | Description |
|---|---|---|---|---|
| `GET` | `/users/` | Bearer | Superuser | Paginated list of all users |
| `POST` | `/users/` | Bearer | Superuser | Create a user (admin) |
| `GET` | `/users/me` | Bearer | Any | Get own profile |
| `PATCH` | `/users/me` | Bearer | Any | Update own profile |
| `DELETE` | `/users/me` | Bearer | Any | Soft-delete own account |
| `GET` | `/users/{id}` | Bearer | Any / Superuser | Get profile by UUID |
| `PATCH` | `/users/{id}` | Bearer | Superuser | Update any user |
| `DELETE` | `/users/{id}` | Bearer | Superuser | Hard-delete any user |
| `POST` | `/users/{id}/verify` | Bearer | Superuser | Mark e-mail verified |
| `POST` | `/users/{id}/deactivate` | Bearer | Superuser | Deactivate an account |

#### Pagination query parameters

| Parameter | Default | Max | Description |
|---|---|---|---|
| `page` | `1` | — | 1-based page number |
| `page_size` | `20` | `100` | Records per page |

#### Example – Get own profile

```bash
curl http://localhost:8000/api/v1/users/me \
  -H "Authorization: Bearer <JWT>"
```

---

## Database Migrations (Alembic)

The project uses **Alembic** with a fully async environment. The `DATABASE_URL` is read directly from `.env` – never stored in `alembic.ini`.

### Common commands

```bash
# Apply all pending migrations
alembic upgrade head

# Roll back one migration
alembic downgrade -1

# Auto-generate a new migration from ORM model changes
alembic revision --autogenerate -m "add_profile_picture_to_users"

# Show current revision
alembic current

# Show migration history
alembic history --verbose
```

### Adding a new model

1. Create the ORM model in `app/models/your_model.py`.
2. Import it in `app/models/__init__.py`.
3. Run `alembic revision --autogenerate -m "add_your_model"`.
4. Review the generated script in `alembic/versions/`.
5. Apply with `alembic upgrade head`.

---

## Running Tests

Tests use an **in-memory SQLite** database via `aiosqlite`, so no PostgreSQL instance is needed.

### Install test extras

```bash
pip install aiosqlite
```

### Run all tests

```bash
pytest
```

### Run with coverage

```bash
pip install pytest-cov
pytest --cov=app --cov-report=term-missing
```

### Run a specific test file

```bash
pytest tests/test_auth.py -v
```

### Run a specific test

```bash
pytest tests/test_auth.py::test_login_success -v
```

### Test architecture

- **`tests/conftest.py`** — session-scoped SQLite engine, per-test transactional rollback, `AsyncClient` fixture, user factories, and auth-header helpers.
- **`tests/test_auth.py`** — covers registration, login, logout, token refresh, and the full end-to-end auth flow.
- **`tests/test_users.py`** — covers all CRUD endpoints, permission checks (regular user vs. superuser), pagination, conflict handling, and verifies that sensitive fields are never exposed.

---

## Architecture Decisions

### Layered architecture

```
HTTP Request
    │
    ▼
Router (app/api/v1/)        ← thin: HTTP in / HTTP out
    │
    ▼
Service (app/services/)     ← business logic, raises domain exceptions
    │
    ▼
ORM Model (app/models/)     ← SQLAlchemy mapped class
    │
    ▼
Database (PostgreSQL / SQLite in tests)
```

- **Routers** translate HTTP concepts (status codes, headers) into and out of service calls.
- **Services** contain all business logic and raise typed Python exceptions (`UserNotFoundError`, etc.), never HTTP exceptions.
- **Models** are pure SQLAlchemy – no business logic.
- **Schemas** (Pydantic) are the contract between the HTTP layer and callers; they are never passed into the ORM.

### Dependency injection

FastAPI's `Depends()` system is used throughout:

- `get_db` – yields an `AsyncSession` with automatic commit/rollback.
- `get_current_user` / `get_current_active_user` / `get_current_superuser` – auth guard chain.
- `get_user_service` – wires the session into `UserService`.
- `PaginationParams` – reusable `page` / `page_size` query parameters.

### Token refresh strategy

The `/auth/refresh` endpoint re-issues a token without credentials. For production with stricter security, add a Redis-backed token denylist and introduce a long-lived **refresh token** (separate from the short-lived access token).

---

## Security Notes

| Topic | Recommendation |
|---|---|
| **SECRET_KEY** | Generate with `openssl rand -hex 32`. Never commit to VCS. |
| **HTTPS** | Always terminate TLS at the load balancer or Nginx in production. |
| **CORS** | Replace `["*"]` in `ALLOWED_ORIGINS` with explicit origins. |
| **Password policy** | Currently enforces 8+ chars, 1 uppercase, 1 digit. Tighten as needed. |
| **Token expiry** | Default 30 min. Shorten for sensitive applications. |
| **Token revocation** | JWTs are stateless. Add a Redis denylist for instant revocation. |
| **Rate limiting** | Add `slowapi` or an Nginx rate-limit rule to the auth endpoints. |
| **Docs in production** | Set `APP_DEBUG=False` to disable `/docs`, `/redoc`, and `/openapi.json`. |

---

## License

This project is released under the [MIT License](https://opensource.org/licenses/MIT).