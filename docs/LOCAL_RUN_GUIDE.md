# Run Medinexa AI on your PC

| | Address |
|---|---|
| Website | `http://localhost:3000` |
| API | `http://localhost:8000` (documentation at `/docs`) |

Everything uses an **empty database on your PC**. It never touches Supabase.

## A. With Docker Desktop

In PowerShell (Windows) or a terminal (Linux), in the extracted folder. On Linux write `python3`:

```
python setup_local.py
docker compose up --build -d
docker compose ps
```

`setup_local.py` asks for the AI provider and makes `.env`, `backend/.env` and `frontend/.env.local`, with fresh random secrets for this PC. Your key stays hidden while you type. It never changes files that exist.

The first start makes the database tables by itself. **The Docker build could not be tested by me.** Way B was run completely.

## B. Without Docker for the website and API

You need Python 3.13, Node.js 22 and PostgreSQL. Only the database can still come from Docker:

```powershell
python setup_local.py
docker compose up -d db
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\uvicorn app.main:app --port 8000
```

In a second window:

```powershell
cd frontend
npm ci
npm run build
npm start
```

With your own PostgreSQL instead: change `DATABASE_URL` in `backend/.env`, then run `backend/database/schema.sql` and the files `001` to `008` from `backend/database/migrations`, in order. Skip `001_phase_1a_rollback.sql`.

## The AI provider

All AI features (chat, photos, lab explanations) use one provider. The key stays in the backend.

| Setting | Meaning |
|---|---|
| `AI_PROVIDER` | `google_gemini`, `groq`, or `openai_compatible` for any other |
| `GOOGLE_GEMINI_API_KEY` | Only for Gemini. The next three are ready made |
| `GOOGLE_GEMINI_MODEL` | `gemini-4-hydrogen`. No other model is ever used in its place |
| `GOOGLE_GEMINI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta` |
| `AI_BASE_URL` | `https://` address. `/v1` is added if there is no path |
| `AI_API_KEY` | The key |
| `AI_MODEL` | Exact model name |
| `AI_VISION_MODEL` | Model for photos. Empty keeps photo features off |
| `AI_API_FORMAT` | `responses` or `chat` |
| `AI_PROVIDER_NAME` | **Patients read this before they agree to send anything.** It must name who really gets the data |

**Test it for real.** This lists the provider's models, then runs the chat, the photo analysis and the lab explanation in both languages, with made-up data. It shows the true error if something fails, and never prints the key. An answer that does not fit the question counts as a failure:

```powershell
docker compose exec backend python check_ai.py --all
```

Without Docker: `.venv\Scripts\python check_ai.py --all` in `backend`.

If you do not know the model name, leave `AI_MODEL` empty, run the check, copy a name from the list into `.env`, then run `docker compose up -d backend`.

### Google Gemini

`python setup_local.py`, choose **4**, and paste your key when it asks. If `.env` exists already, change these lines in it instead, then run `docker compose up -d backend`:

```
AI_PROVIDER=google_gemini
GOOGLE_GEMINI_API_KEY=your key
```

Then run `check_ai.py --all`. For Gemini it also tries a wrong key, a model that does not exist, and a time limit.

| Point | Fact |
|---|---|
| Model | `gemini-4-hydrogen` is a [released model](https://ai.google.dev/gemini-api/docs/changelog), since 12 November 2026. Whether **your key** may use it is only known after the check |
| Format | Google's own Interactions API, not the OpenAI format. One request per question, `store: false`, so Google does not keep the conversation for later use |
| Free tier | Google may use what is sent to improve its products, and people may read it. **Made-up data only** |
| **Medical use** | [Google's terms](https://ai.google.dev/gemini-api/terms) do not allow the API in clinical practice or to give medical advice, or in apps for people under 18. A demo with made-up data is your own decision. **Ask a lawyer before real patients use it** |

### About `api.xingchiapi.com`

**Not tested.** No key was available, and this address was blocked in my test environment. What I found, all from other people and not from the provider:

| Finding | Source |
|---|---|
| It speaks only the Responses format, and only as a stream. Medinexa does this | [xingchi-proxy](https://github.com/vlelyavin/xingchi-proxy) |
| **It admits only certain coding programs and answers `403 client_not_allowed` to others** | Same |
| It resells capacity of Codex subscriptions from a shared pool, which can run empty | Same |
| Model names change often. `gpt-6.3-astra` and `gpt-6-astra` were seen | Same, and [NEXUS](https://github.com/swew24020-dot/NEXUS_CHINAGENT) |
| No privacy policy, terms or owner was found | |

- Medinexa sends its own name, `MedinexaAI/1.0`. It does **not** pretend to be a coding program to get past that rule. If you get `client_not_allowed`, ask the provider to allow your app, or use another provider.
- **Never send real patient data through it.** An unknown company would read chats, photos and lab reports. Use it with made-up data only.
- For the demo, a [Groq](https://console.groq.com) or official OpenAI key is the safer choice. OpenAI: `AI_BASE_URL=https://api.openai.com/v1`, `AI_API_FORMAT=responses`.

## Stop, start again, start over

| Want | Command |
|---|---|
| Stop, keep the data | `docker compose stop` |
| Start again | `docker compose up -d` |
| See errors | `docker compose logs --tail=50 backend` |
| **Delete the demo database** | `docker compose down -v` |

After `down -v`, the next start makes a new empty database.

## If something goes wrong

| Problem | Do this |
|---|---|
| `Run python setup_local.py first` | Do that |
| **The browser says `ERR_CONNECTION_REFUSED`** | The project is not running on this computer. Run `docker compose up -d`, then `docker compose ps -a`. If something is not **Up**, run `docker compose logs --tail=40` |
| Port 3000, 8000 or 5433 is in use | Close the other program, for example an older copy of this project |
| "The AI assistant is temporarily unavailable" | Run `check_ai.py`. It shows the reason |
| Sign-in does not stay | Open `http://localhost:3000`, not `127.0.0.1` |
| Password refused by the database | `.env` was made again while the old database stayed. `docker compose down -v`, then start |
