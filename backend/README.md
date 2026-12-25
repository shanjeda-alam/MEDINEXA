# Medinexa AI: FastAPI backend

Windows PowerShell, from this folder:

```powershell
Copy-Item .env.example .env      # then fill it in
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

The database files depend on what the database already has: see [docs/SUPABASE_SETUP.md](../docs/SUPABASE_SETUP.md).

| Task | Command |
|---|---|
| Check production settings | `python preflight.py` |
| Run tests | `pytest` |
| Give or remove admin access | `python manage_admin.py grant person@example.com` |

**Tests erase their database.** They only accept a local PostgreSQL database with `test` in its name, set through `TEST_DATABASE_URL`. They never read `.env`.

`seed_demo_user.py` creates an account with a publicly known password. **Never run it against production.**
