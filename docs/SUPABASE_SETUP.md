# MedinexaAI — Supabase PostgreSQL & Google OAuth Setup

This guide explains how to connect **MedinexaAI / Doctor SphareAi** to your **Supabase** project (PostgreSQL + Google OAuth) while preserving all existing features (Groq AI chatbot, medical image analysis, Google Maps/nearby hospitals, doctor & hospital directory, and blood bank).

---

## 1. Environment Variables

### Backend (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and set:

```env
DATABASE_URL=postgresql://postgres:<YOUR_DB_PASSWORD>@db.<YOUR_PROJECT_REF>.supabase.co:5432/postgres?sslmode=require
SUPABASE_URL=https://<YOUR_PROJECT_REF>.supabase.co
SUPABASE_ANON_KEY=<YOUR_SUPABASE_ANON_KEY>
SUPABASE_JWT_SECRET=<YOUR_SUPABASE_JWT_SECRET>
# Optional server-side admin key (NEVER expose in frontend/.env.local)
SUPABASE_SERVICE_ROLE_KEY=
```

> **Note:** If `DATABASE_URL` is unset, the backend automatically falls back to the local MySQL configuration (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) as a safe rollback path.

### Frontend (`frontend/.env.local`)
Copy `frontend/.env.example` to `frontend/.env.local` and set:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=https://<YOUR_PROJECT_REF>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<YOUR_SUPABASE_ANON_KEY>
```

---

## 2. Supabase Dashboard Configuration (Google OAuth)

1. Open **Supabase Dashboard → Authentication → Providers → Google** and enable Google.
2. In **Google Cloud Console → APIs & Services → Credentials**:
   - Create an **OAuth 2.0 Client ID** (Web application).
   - Add **Authorized redirect URI**: `https://<YOUR_PROJECT_REF>.supabase.co/auth/v1/callback`
   - Paste the **Client ID** and **Client Secret** into Supabase's Google provider settings.
3. In **Supabase Dashboard → Authentication → URL Configuration**:
   - **Site URL**: `http://localhost:3000` (or your production Vercel URL)
   - **Redirect URLs**:
     - `http://localhost:3000/auth/callback`
     - `https://<your-production-domain>/auth/callback`

---

## 3. Row-Level Security (RLS) & Security Notes

- **Never expose `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, or `DATABASE_URL` in `frontend/.env.local` or any `NEXT_PUBLIC_*` variable.**
- FastAPI connects directly to PostgreSQL via `DATABASE_URL` (server-side only) and validates Supabase user access tokens in `backend/app/security.py` (`verify_supabase_access_token`) before issuing or accepting user sessions.
- If you enable RLS on Supabase tables accessed directly by the browser client:
  - `hospitals`, `doctors`, `doctor_hospitals`: `SELECT` may be public/authenticated; restrict `INSERT/UPDATE/DELETE` to server/service role.
  - `users`, `patient_profiles`, `chat_history`, `blood_requests`: restrict to `auth.uid()` / authenticated owner only.

---

## 4. Import JSON Datasets into Supabase PostgreSQL

Once `DATABASE_URL` is configured in `backend/.env` and your Supabase SQL schema has been executed:

```powershell
cd F:\medinexa-ai.tech\backend
.\.venv\Scripts\python.exe -m app.hospital_importer
```

This script is **idempotent** (safe to rerun without duplicating records) and imports:
- `backend/Data/hospitals.json` -> `hospitals`
- `backend/Data/doctors (1).json` -> `doctors` and `doctor_hospitals`
- Validates `backend/Data/bloodBank.json` (`512` demo records)

---

## 5. Run Locally

**Backend:**
```powershell
cd F:\medinexa-ai.tech\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

**Frontend:**
```powershell
cd F:\medinexa-ai.tech\frontend
npm run dev
```
