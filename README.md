# MedinexaAI (Doctor SphareAi)

Healthcare web application built with **Next.js 16** (`frontend/`) and **FastAPI + SQLAlchemy** (`backend/`). The backend supports local MySQL (XAMPP) and PostgreSQL (including Supabase).

## Run with Docker

This setup runs `frontend` (port `3000`) and `backend` (port `8000`) in Docker containers. By default, the backend connects to your **existing XAMPP MySQL** database on the Windows host (`host.docker.internal:3306`); set `DATABASE_URL` to use Supabase PostgreSQL instead.

### Prerequisites

1. **Docker Desktop for Windows** installed and running.
2. Either XAMPP MySQL started on port `3306`, or a Supabase project with its PostgreSQL connection string.
3. For Supabase, run `backend/database/schema.sql` in the Supabase SQL Editor. For a fresh MySQL database, create `doctorsphareai`; the backend creates its tables at startup.

### XAMPP MySQL Networking & Port Configuration

By default, XAMPP MySQL allows `root` connections only from `localhost` (`127.0.0.1`). Because the FastAPI container connects from the Docker bridge network via `host.docker.internal`, verify these two settings:

1. **Port & Bind Address (`C:\xampp\mysql\bin\my.ini`):**
   - Ensure `port=3306` is active.
   - If `bind-address` is set to `127.0.0.1`, comment it out (`# bind-address = 127.0.0.1`) or set `bind-address = 0.0.0.0`, then restart MySQL in XAMPP.
2. **Grant Host-Docker Access in phpMyAdmin (SQL tab):**
   Create a dedicated local dev user or allow `root` from the Docker gateway (recommended: create a dedicated user in local dev):
   ```sql
   CREATE USER IF NOT EXISTS 'medinexa_docker'@'%' IDENTIFIED BY 'your_local_password';
   GRANT ALL PRIVILEGES ON doctorsphareai.* TO 'medinexa_docker'@'%';
   FLUSH PRIVILEGES;
   ```
   Then set `DB_USER=medinexa_docker` and `DB_PASSWORD=your_local_password` in your root `.env` file.
3. **Windows Firewall:** If prompted, allow `mysqld.exe` on private/local networks so Docker Desktop can reach port `3306`.

### Configure Root `.env`

```powershell
cd F:\medinexa-ai.tech
Copy-Item .env.example .env
```
Edit `.env` to set a strong `JWT_SECRET`, your database connection (`DATABASE_URL` for Supabase, or the XAMPP `DB_*` values), your `GROQ_API_KEY`, and `GOOGLE_MAPS_API_KEY`. The Maps key is passed only to the Next.js server. Never commit `.env` or expose credentials in `NEXT_PUBLIC_*` variables.

### Google Maps Platform setup for Nearby Hospitals

1. In Google Cloud Console, enable **Places API (New)** for the project and link a billing account. Nearby Search requires a field mask; requesting phone numbers and websites can use a higher-priced Places SKU. Configure quota limits and billing alerts.
2. Create a separate API key for the Next.js server. Restrict its allowed API to **Places API (New)**. Use a separate development key; restrict production keys by the Next.js server's public IP address. Do not use website/referrer restrictions for this server-to-server request, and never put the key in browser code or a `NEXT_PUBLIC_*` variable.
3. Set `GOOGLE_MAPS_API_KEY` in the root `.env` when using Docker Compose. For native Next.js development, set it in `frontend/.env.local` (copy `frontend/.env.example`) and restart `npm run dev`.
4. The feature uses the browser's Geolocation API only after the user clicks the location button. Coordinates are sent to the Next.js Route Handler for the search and are not saved to MySQL. Google Places results are displayed with Google Maps attribution. The Directions link opens Google Maps in a browser and does not require the Google Maps mobile app or Directions API.

See Google's [Nearby Search (New) guide](https://developers.google.com/maps/documentation/places/web-service/nearby-search), [Places API setup](https://developers.google.com/maps/documentation/places/web-service/get-api-key), and [API key security best practices](https://developers.google.com/maps/api-security-best-practices) for current requirements and terms.

### Windows PowerShell Commands

**Build and start both containers:**
```powershell
cd F:\medinexa-ai.tech
docker compose up --build -d
```

**Seed the local development demo user (`shanjida@gmail.com`) inside the running backend container (idempotent):**
```powershell
docker compose exec backend python seed_demo_user.py
```

**Inspect container status and logs:**
```powershell
docker compose ps
docker compose logs -f
docker compose logs -f backend
docker compose logs -f frontend
```

**Stop containers:**
```powershell
docker compose down
```

**Rebuild containers after code or `.env` changes:**
```powershell
docker compose up --build -d --force-recreate
```

### Verify Running Services

- Frontend: `http://localhost:3000`
- Login: `http://localhost:3000/login`
- Backend Health Check: `http://localhost:8000/api/health`
