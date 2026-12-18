# Deploy Guide — Render + Neon (PostgreSQL)

This guide walks you through creating the Neon database and configuring
Render so the Global Political Simulator runs on a single process (web +
bot polling) under the free plan.

## 1. Create Neon database

1. Open the [Neon Console](https://console.neon.tech/).
2. Click **New Project** → give it a name (e.g. `gps-neon`).
3. In the project, click **Add Branch** → `main` (or create a new one).
4. Click **Connect** → **Connect to existing repository** (GitHub / GitLab).
5. In the **Database** panel, click **Create database**.
6. Choose a **PostgreSQL version** ≥ 13 (17 recommended).
7. Wait for the database to be ready — Neon will show the connection
   string like:

```
postgres://db_owner:PASSWORD@EP-xxxx.us-east-2.aws.neon.tech:5432/neondb
```

8. **Copy the full connection string** (you'll paste it into Render's
   environment variables later).

## 2. Configure Render

1. In the Render dashboard, click **New Site** → **Connect repository**.
2. Select your GitHub repo (Global Political Simulator).
3. Choose **Blueprint** (auto-detect `render.yaml`) or **Manual Setup**.
4. If manual, add these **Environment Variables**:

| Variable        | Value / Example                                    |
|-----------------|----------------------------------------------------|
| `DATABASE_URL`  | `postgresql+psycopg://postgres:PASSWORD@host:5432/dbname` |
| `TELEGRAM_BOT_TOKEN` | Token from @BotFather                            |
| `ADMIN_API_KEY`  | Any secret (e.g. `my-secret-key`)                 |
| `BOT_TOKEN`     | Same as `TELEGRAM_BOT_TOKEN` (Render alias)       |
| `ADMIN_USERNAMES` | Comma-separated Telegram usernames, e.g. `alice,bob` |

Note: Render injects `PORT` automatically — do NOT set it yourself. The
app reads `PORT` from the environment and uses it for BOTH uvicorn (web)
and the bot's API calls (`settings.self_api_url` →
`http://127.0.0.1:<PORT>`). If you hard-set `PORT`, the bot will call the
wrong port and `/status` will silently fail.

5. Set **Build Command** (if not auto from `render.yaml`):

```
pip install -r requirements-prod.txt
alembic upgrade head
```

6. Set **Start Command**:

```
python -m app.main
```

7. Click **Create Web Service**.

Render will now:

1. Install dependencies.
2. Run `alembic upgrade head` (the `alembic.ini` targets your
   `DATABASE_URL` and widens PK columns automatically to String(4) for
   PG).
3. Run the app, whose `lifespan` lifespan manager:
   - Creates tables via `Base.metadata.create_all` (idempotent over the
     alembic schema).
   - Starts the APScheduler background job (`run_tick` every 6 seconds
     configured by `SECONDS_PER_GAME_DAY`).
   - Starts Telegram bot polling inside the **same process** (so the
     Render free plan doesn't idle-sleep a separate worker).
   - Exposes `/health` which probes the DB and returns 503 if it's
     down.

## 3. First-run checklist

After the service comes up (allow ~30 seconds for the first build + alembic):

1. Visit `https://<your-service>.onrender.com/health` → should return
   `{"status":"ok"}` (the `/health` probe verifies the DB is reachable).
2. Visit `https://<your-service>.onrender.com/api/sim` → should return a
   JSON with `day: 0, paused: false`.
3. Visit `https://<your-service>.onrender.com/api/world` → should return
   a list of 190 countries.
4. Check the Render logs for:

```
[bot] polling (web app: http://localhost:5173, api: <API_BASE>) — Ctrl+C to stop
```

If the /health endpoint returns a 503, re-check that `DATABASE_URL`
includes the correct host/port/db name and that Neon's IP whitelist
(if any) permits Render's outbound egress.

## 4. Telebot admin access

To allow specific Telegram users to run `/pause` and `/resume`:

1. Add their usernames (without `@`) to the `ADMIN_USERNAMES` env var,
   comma-separated, e.g. `ADMIN_USERNAMES=alice,bob`.
2. The bot's `is_admin()` middleware checks the current user's username
   against this list. The real admin-auth (admin API `/pause`, `/resume`)
   still uses `ADMIN_API_KEY` header.

## 5. Optional: Local deployment using Neon

If you want to test against a local Neon database before pushing to
Render:

1. Install Neon CLI or start a Neon project locally (via Docker).
2. Set `DATABASE_URL` to its connection string (same format as above).
3. Run the full deployment sequence yourself:

```
pip install -r requirements-prod.txt
alembic upgrade head
python -m app.main
```

You should see the same output as Render, and the `tools/rehearse_deploy.py`
script already validated this exact flow (validated on PostgreSQL 17).
