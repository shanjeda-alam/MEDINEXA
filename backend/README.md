# Doctor SphareAi — FastAPI Backend

## Supabase PostgreSQL Setup

1. In Supabase, open **SQL Editor**, paste the contents of `backend/database/schema.sql`, and run it. Do not run `CREATE DATABASE` or `USE`; Supabase already provides the project database.
2. Copy the PostgreSQL connection string from the Supabase project settings and set it in `backend/.env`:
   ```dotenv
   DATABASE_URL=postgresql://postgres:<password>@<host>:5432/postgres?sslmode=require
   ```
   Use the connection string provided for your deployment/network and keep its password private. For Docker Compose, set `DATABASE_URL` in the root `.env` instead.
3. Install dependencies and start the backend using the steps below. The application creates any missing tables at startup; running the SQL schema first is also supported.

## Local MySQL (XAMPP) Setup

### 1. Start Apache and MySQL in XAMPP
1. Open **XAMPP Control Panel**.
2. Click **Start** next to **Apache** and **MySQL** (verify MySQL is running on port `3306`).

### 2. Create the Database in phpMyAdmin
1. Open `http://localhost/phpmyadmin` in your browser.
2. Create a database named `doctorsphareai`. The PostgreSQL `schema.sql` is for Supabase and must not be imported into MySQL.
3. The backend creates its MySQL tables at startup.

### 3. Configure the Backend `.env` File
```powershell
cd F:\medinexa-ai.tech\backend
Copy-Item .env.example .env
```
Leave `DATABASE_URL` unset to use XAMPP MySQL. Edit `.env` if your XAMPP MySQL user/password differs from `root` with an empty password, and set a strong random `JWT_SECRET`. Nearby hospital search is served by the Next.js Route Handler; configure its Google Maps key in `frontend/.env.local` for native development or the root `.env` for Docker Compose.

For Injury Studio image analysis, keep your existing `GROQ_API_KEY` unchanged and set:
```dotenv
GROQ_VISION_MODEL=qwen/qwen3.8-27b
```
This is a vision-capable Groq model; restart the backend after changing the setting.

### 4. Install Python Dependencies in a Virtual Environment
```powershell
cd F:\medinexa-ai.tech\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 5. Run the Idempotent Seed Script
```powershell
python seed_demo_user.py
```
If `shanjida@gmail.com` already exists, the script will not duplicate it. To safely reset its password:
```powershell
python seed_demo_user.py --reset-password
```

### 6. Start the FastAPI Backend on Port 8000
```powershell
uvicorn app.main:app --reload --port 8000
```
Health check: `http://localhost:8000/api/health`

### 7. Start Next.js on Port 3000
In a separate PowerShell terminal:
```powershell
cd F:\medinexa-ai.tech\frontend
npm run dev
```
Open `http://localhost:3000`.
