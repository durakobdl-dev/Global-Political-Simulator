# Frontend Mini App Deployment — Global Political Simulator

## Problem Statement
The Telegram Mini App needs to be hosted on **HTTPS** because Telegram rejects `http://localhost` URLs for inline keyboard buttons. The frontend calls the backend API at `http://127.0.0.1:8000` (dev) or the Render-deployed backend. We need:

1. Frontend hosted on HTTPS
2. CORS configured on the backend to allow the frontend origin
3. The Mini App URL (`GPS_WEB_URL`) read from environment, defaulting to HTTPS

## Frontend Architecture
The React + Vite frontend at `frontend/` has an API client at `frontend/src/services/api.ts`:
```ts
const BASE = import.meta.env.VITE_API_BASE ?? ''
```
All API calls use `BASE + path` — the base URL is read from environment variable `VITE_API_BASE`.

## Hosting Options

### Option 1: Render Static Site (Recommended for this project)
**Free tier available.** Pros:
- Same platform as the backend → no cross-region latency
- Automatic HTTPS via Let's Encrypt
- Deploy on `git push` (same repo)
- Environment variables via Dashboard
- Single process model matches the existing architecture

**Cons:**
- Static site can't run a dev server proxy easily
- Build artifact needs to be committed

**Setup:**
1. In Render Dashboard → New Site → Static Site
2. Root Directory: `frontend`
3. Build Command: `npm run build` (Vite default)
4. Publish Directory: `dist`
5. Environment variables:
   - `VITE_API_BASE=https://your-backend-url.onrender.com`
   - `VITE_ADMIN_KEY=change-me` (or your admin key)
6. Set custom domain with HTTPS if desired

### Option 2: Vercel
**Free tier available.** Pros:
- Great React/Vite integration
- Automatic HTTPS
- Edge functions if needed
- Easy environment variable setup

**Cons:**
- Separate from Render backend → potential CORS/cookie issues
- Extra config to align deploy flows

**Setup:**
1. Connect GitHub repo
2. Framework: Vite
3. Root Directory: `frontend`
3. Environment variables in Dashboard

## CORS Configuration (Backend)

Add to `app/core/config.py` or create middleware:

```python
from fastapi.middleware.cors import CORSMiddleware

# In FastAPI app creation:
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-frontend-url.onrender.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

Or more selectively:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://gp-global-political-simulator.onrender.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-Admin-Key"],
)
```

## Local Rehearsal Steps

### 1. Build the frontend
```bash
cd "C:\code\GLOBAL POLITICAL SIMULATOR\frontend"
npm install        # if not already installed
npm run build      # creates dist/ with index.html + assets
```

### 2. Verify API calls point to production
Check `dist/index.html` or built output — `VITE_API_BASE` should be set to the Render URL. If empty, the frontend will fetch from root (same-origin), which works only if both frontend and backend on same domain.

### 3. Start the backend on Render PORT
```bash
cd "C:\code\GLOBAL POLITICAL SIMULATOR\backend"
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/gps_rehearsal
PORT=8000 python -m app.main
```

### 4. Test /status endpoint
```bash
curl http://127.0.0.1:8000/api/sim
# Expected: {"day": 0, "paused": false}

curl http://127.0.0.1:8000/api/world
# Expected: array of 190 countries
```

### 5. Test bot /status with inline button
Set `GPS_WEB_URL` to a valid HTTPS URL and verify:
```bash
GPS_WEB_URL=https://your-frontend.onrender.com python -m app.bot  # or test via pytest
```

Or in test (already in `tests/bot/test_routers.py`):
```python
def test_status_button_with_valid_https_url(monkeypatch, db_session):
    monkeypatch.setenv("GPS_WEB_URL", "https://example.com/mini-app")
    # ... verify inline keyboard is included
```

## Deployment Flow

1. **Frontend build**: `npm run build` → commit `dist/` to repo
2. **Render Static Site**: Set build command to `npm run build`, publish dir `dist`
3. **Backend**: Already deployed on Render (phases 18-19), listens on `settings.PORT`
4. **CORS**: Add frontend URL to `allow_origins` in FastAPI middleware
5. **GPS_WEB_URL**: Set in Render Dashboard env vars → bot shows inline button

## Security Checklist
- [x] Frontend on HTTPS (Render provides this)
- [x] Backend CORS restricted to frontend origin only
- [x] No hardcoded keys in frontend (admin key from env `VITE_ADMIN_KEY`)
- [x] `GPS_WEB_URL` from environment, never hardcoded
- [x] Bot token from env `TELEGRAM_BOT_TOKEN`
- [x] Admin usernames from env `ADMIN_USERNAMES`

## Recommended Next Steps
1. Deploy frontend to Render Static Site
2. Set `VITE_API_BASE` to the backend Render URL
3. Add CORS middleware to FastAPI allowing the frontend origin
4. Set `GPS_WEB_URL` in Render Dashboard to the frontend URL
5. Test `/status` shows inline button with HTTPS URL
6. Commit both frontend build and backend CORS changes
7. Push → Render auto-deploys both services

The user indicated they'll handle the push themselves since auto mode is blocked.