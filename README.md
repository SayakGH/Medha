# Medha

Implemented 

Simple JWT authentication (access + rotating database-backed refresh tokens) and role-based access control (`admin`, `learner`) using FastAPI, SQLAlchemy ORM, and SQLite.

## Folder Structure

```text
src/medha/
├── __init__.py
├── main.py
├── dependencies.py
├── config/
│   ├── __init__.py
│   └── settings.py
├── database/
│   ├── __init__.py
│   └── connection.py
├── models/
│   ├── __init__.py
│   ├── user.py
│   └── refresh_token.py
├── schemas/
│   ├── __init__.py
│   ├── auth.py
│   └── user.py
├── security/
│   ├── __init__.py
│   ├── password.py
│   └── tokens.py
└── routes/
    ├── __init__.py
    ├── auth.py
    └── users.py
```

## Setup

1. Copy `.env.example` to `.env` and fill in your `DATABASE_URL` (defaults to SQLite: `sqlite:///./medha.db`) and a strong `SECRET_KEY`.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   Or with `uv`:
   ```bash
   uv sync
   ```
3. Run the server:
   ```bash
   uvicorn medha.main:app --reload
   ```
   (If not installed into your environment via `uv sync`, run with `PYTHONPATH=src`.)
4. Open Swagger UI at `http://127.0.0.1:8000/docs`.

## Endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/` | Public | Health check |
| POST | `/auth/signup` | Public | Register a `learner` |
| POST | `/auth/login` | Public | Authenticate and issue tokens |
| POST | `/auth/refresh` | Valid refresh token | Rotate tokens |
| GET | `/users/` | Admin only | List all registered users |

## Provisioning an Admin

Public signup always creates users with `role="learner"`. To create an admin user, run a trusted one-off command against your configured database:

```bash
python -c "from medha.database import SessionLocal; from medha.models import User; from medha.security import hash_password; db = SessionLocal(); db.add(User(username='admin1', email='admin@example.com', hashed_password=hash_password('ChangeMe123!'), role='admin', is_active=True)); db.commit(); db.close()"
```
