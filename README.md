# Medinexa AI

Healthcare information web app: **Next.js 16** (`frontend/`), **FastAPI + SQLAlchemy** (`backend/`) and **PostgreSQL on Supabase**. MySQL/XAMPP is no longer supported.

- **Running it on your PC: [docs/LOCAL_RUN_GUIDE.md](docs/LOCAL_RUN_GUIDE.md)**
- Going live: [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
- Supabase database: [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md)
- What is built and what is not: [docs/IMPLEMENTATION_MATRIX.md](docs/IMPLEMENTATION_MATRIX.md)
- Is it ready to go live: [docs/PRODUCTION_READINESS_REPORT.md](docs/PRODUCTION_READINESS_REPORT.md)
- What changed: [docs/IMPLEMENTATION_REPORT.md](docs/IMPLEMENTATION_REPORT.md)
- Test results: [docs/TEST_REPORT.md](docs/TEST_REPORT.md)
- Showing it at a hackathon: [docs/HACKATHON_DEMO_GUIDE.md](docs/HACKATHON_DEMO_GUIDE.md)

## Run locally

`python setup_local.py`, then `docker compose up --build -d`, then open `http://localhost:3000`. Details, and the way without Docker: [docs/LOCAL_RUN_GUIDE.md](docs/LOCAL_RUN_GUIDE.md).

Never commit `.env` files or put real values in `.env.example`.

## Languages

The English text is the key. Bangla is in `frontend/src/i18n/bn.json`. After adding text, wrap it in `t("...")`, add the Bangla, and run `npm run check:i18n`, which fails when anything is missing.
