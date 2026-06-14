# LinkedIn reader agent

A **personal, read-only** LinkedIn content reader. Type a keyword (e.g.
"Generative AI"), pick filters (past 24 hours, sort by latest, …), and the
agent returns matching posts as text with an LLM digest — cache-first, public
web search second, and only as a last resort via your own logged-in LinkedIn
session in a visible browser window.

> ## ⚠️ Compliance warning — read this first
>
> LinkedIn's User Agreement **prohibits automated access** to its services.
> By running the Tier 2 (logged-in browser) path of this tool you accept that
> risk yourself, including possible restriction of your LinkedIn account.
> This tool is deliberately built to minimize that risk, but it cannot
> eliminate it. Use it only on your **own** account, for your **own** reading.

## What it will and will not do

Enforced in code (`backend/agent/compliance_guard.py`), not just by convention:

- **Read-only action whitelist.** The browser layer exposes exactly three
  operations: `navigate`, `scroll`, `read_dom`. No code exists anywhere in
  this repository that can like, comment, message, connect, share, follow,
  or post.
- **No automated login.** The agent never sees or types credentials. You log
  in manually, once, in a headed browser window; the session cookie lives only
  in the persistent browser profile directory.
- **Human pacing.** A random 3–8 second delay before every browser action.
- **Hard limits.** 1 navigation per search, max 3 scrolls per search, and
  daily caps (default 5 live searches / 100 posts) tracked in the database.
  At the cap, the API returns 429 and refuses to fetch.
- **Cache-first.** Results come from the local cache whenever possible; only
  genuinely new posts are fetched.
- **Public route preferred.** Tier 1 tries a free public web search
  (`site:linkedin.com/posts "<keyword>"`) that needs no login. Tier 2 (the
  logged-in browser) runs only when Tier 1 returns too few results — the
  decision is explicit and logged.
- **Own-data scope.** No profile enumeration, no bulk harvesting. The agent
  reads only what your own search-results page shows.

## Architecture

```
React (Vite + TS)  ──REST/SSE──▶  FastAPI
                                    ├─ compliance_guard  (whitelist, pacing, caps)
                                    ├─ Tier 1: public web search   (no login)
                                    ├─ Tier 2: Playwright, headed, persistent profile
                                    ├─ PostgreSQL  (post cache, query log, rate limits)
                                    ├─ ChromaDB    (semantic search over cached posts)
                                    └─ LiteLLM     (Ollama / OpenAI / Anthropic / Gemini)
```

## Setup

### 1. Databases

```bash
docker compose up -d          # Postgres on :5432, ChromaDB on :8001
```

Zero-setup alternative: skip Docker and set
`DATABASE_URL=sqlite:///./linkedin_reader.db` and `CHROMA_URL=` (empty) in
`.env` — SQLite plus an embedded on-disk Chroma will be used instead.

### 2. Backend

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate    # Windows
pip install -r requirements.txt
playwright install chromium
copy ..\.env.example .env                          # then edit as needed
alembic upgrade head                               # (tables are also auto-created on startup)
uvicorn main:app --reload
```

API docs at <http://localhost:8000/docs>.

### 3. Manual LinkedIn login (one time)

```bash
cd backend
python login_helper.py
```

A Chromium window opens at the LinkedIn login page. **Log in yourself** —
the tool never types credentials. When you can see your feed, press Enter in
the terminal. Your session now persists in `BROWSER_PROFILE_DIR` and Tier 2
fetches will reuse it. If the session ever expires, searches that need Tier 2
return a clear "not logged in" message telling you to run this again.

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

## Configuration

Copy `.env.example` to `backend/.env`. Keys:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Postgres (default) or `sqlite:///...` fallback |
| `CHROMA_PATH` / `CHROMA_URL` | Embedded Chroma dir, or server URL (compose: `http://localhost:8001`) |
| `LLM_PROVIDER`, `DEFAULT_MODEL` | Default LLM (e.g. `ollama/qwen2.5`) |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` | Only needed for paid models |
| `OLLAMA_BASE_URL` | Local Ollama endpoint |
| `BROWSER_PROFILE_DIR` | Persistent Chromium profile (your LinkedIn session lives here — keep it private) |
| `DAILY_SEARCH_CAP`, `DAILY_POST_CAP` | Hard daily limits (default 5 / 100) |

LinkedIn credentials are **never** stored anywhere — not in `.env`, not in the
database. The session exists only inside the browser profile directory.

## How a search flows

1. `POST /search` (or `GET /search/stream` for live SSE progress) receives
   `{ keyword, filters, model }`.
2. Daily rate limit is checked → 429 with a friendly message if exhausted.
3. The selected LLM normalizes the query.
4. Cache-first: Postgres (structured) + ChromaDB (semantic) hits return
   immediately as partial results.
5. Tier 1: public web search for `site:linkedin.com/posts "<keyword>"`.
6. Tier 2 (only if results are still too few): the guarded headed browser
   opens LinkedIn's native content search, scrolls ≤ 3 times, reads the DOM.
7. New posts are persisted to Postgres and embedded into ChromaDB.
8. The LLM ranks and writes a short digest; the UI shows quota remaining and
   whether results came from cache or live.

## Notes & limitations

- LinkedIn's DOM class names change frequently; `backend/agent/extractor.py`
  is defensive but its selectors may need occasional updates.
- The "From: people you follow / 1st connections" and "Articles" filters have
  no stable public URL facet and currently degrade to "anyone"/"any" —
  intentionally, since the alternative would require harvesting member URNs.
- Tier 1 (public search) results carry no reliable timestamp or reaction
  counts; they rank below fresher Tier 2 posts in the digest.
