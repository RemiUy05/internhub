# InternHub

A personalized internship tracker — "Spotify, but for internships." Add postings
manually (no scraper, no web requests to third parties), and InternHub
auto-categorizes each one into Software Engineering / AI-ML / Cybersecurity /
Data Science (a posting can land in more than one category), then gives each
user a personalized dashboard with save/bookmark, filters, search, resume
matching, and skill-trend analytics.

This has been built and tested end-to-end — it works out of the box, and
loads a handful of bundled sample postings on first run so the dashboard
isn't empty.

## Why no scraper?

Earlier versions of this project pulled live postings from a GitHub-hosted
internship list. This version removes that entirely: no background jobs hit
the network, nothing scrapes any external site, and every posting in the
database got there because a user typed it in through the "Add a job" form.
That means:
- It runs completely offline
- There's nothing to break when a source site changes its markup
- You control exactly what's in your database

## Features

- **Auth**: register/login/logout with hashed passwords (Flask-Login + Werkzeug)
- **Onboarding preferences**: school, major, grad year, interests
- **Manual job entry**: an "Add a job" form (sidebar) — paste in a company,
  title, location, and description, and it's auto-categorized immediately
- **Classifier**: keyword-based, multi-label (e.g. "ML Software Engineer Intern"
  gets tagged both SWE *and* AI/ML)
- **Duplicate detection**: hash of company+title+location — re-adding the same
  posting updates it instead of creating a duplicate
- **Dashboard**: category counts + personalized "Recommended for you"
- **Browse/filter**: role, location, company, posted-within, free-text search,
  hide-applied
- **Save/bookmark** (heart icon), **hide/mark applied**, **delete posting**
- **Company pages** (`/company/<name>`)
- **Skill trends** page (Python, AWS, Docker, etc. — % of postings mentioning each)
- **Resume match**: upload a `.pdf`/`.txt` resume or paste text, and InternHub
  extracts your skills and shows a `%` match badge on every job card, plus a
  "best matches for you" list with missing skills called out
- **Email alerts**: a daily digest ("5 new Software Engineering internships...")
  for postings added since your last alert. Works out of the box in
  "log to console" mode; sends real email once you configure SMTP (below)
- **Dark mode** toggle (persisted in the browser)
- **Sample data**: 15 realistic bundled postings load automatically the first
  time you run the app, so there's something to look at immediately

---

## Setup (step by step)

### 1. Prerequisites
- Python 3.10+ installed (`python3 --version` to check)
- pip

### 2. Unzip and enter the project
```bash
unzip internhub.zip
cd internhub
```

### 3. Create a virtual environment (recommended)
```bash
python3 -m venv venv

# macOS/Linux
source venv/bin/activate

# Windows (PowerShell)
venv\Scripts\Activate.ps1
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Run the app
```bash
python app.py
```
The first time it starts, it will:
- Create `database/jobs.db` (SQLite) automatically
- Load 15 sample internship postings (Google, Anthropic, Stripe, etc.) so the
  dashboard isn't empty — this only happens once, when the jobs table is empty
- Start a background scheduler for the (optional) daily email digest

You'll see output like:
```
[seed] Loaded 15 sample postings to get you started.
 * Running on http://127.0.0.1:5000
```

### 6. Open it
Go to **http://127.0.0.1:5000** in your browser. Register an account, pick your
interests, and you'll land on your dashboard. Click **"+ Add a job"** in the
sidebar any time you want to add a real posting — it gets categorized
automatically based on the title/description you enter.

> If login seems to immediately kick you back out (rare, browser-dependent),
> your browser isn't treating `127.0.0.1` as secure-cookie-eligible. Set
> `FLASK_DEBUG=true` in `.env` for local development to relax that, or use
> `http://localhost:5000` instead, which every major browser trusts.

### 7. Stopping / restarting
`Ctrl+C` to stop. Your data persists in `database/jobs.db` between runs.

---

## Project structure
```
internhub/
├── app.py                    # Flask app, routes
├── config.py                  # config (DB path, SMTP settings)
├── extensions.py               # db / login_manager singletons
├── models/__init__.py            # User, Job, JobCategory, SavedJob, AppliedJob
├── scraper/                    # (name kept for continuity - no longer scrapes anything)
│   ├── classify.py               # keyword-based multi-label classifier
│   ├── jobs_service.py             # create/update a posting + dedup + auto-classify
│   ├── seed_data.py               # bundled sample postings, loaded once on first run
│   ├── resume.py                 # PDF/text resume parsing + skill extraction
│   ├── email_alerts.py             # daily digest composition + SMTP sending
│   └── scheduler.py               # APScheduler wiring for the email digest
├── templates/                  # Jinja2 templates
├── static/css/style.css          # styling (light/dark mode)
├── static/js/main.js             # dark mode toggle
└── database/                   # SQLite file lives here (gitignored)
```

## Adding postings
Every posting goes through the same path, whether it came from the seed data
or a user: `scraper/jobs_service.create_or_update_job(...)`. If you want to
bulk-load your own list later (e.g. from a CSV), write a small script that
calls that function in a loop — no need to touch the web form.

## Configuring email alerts (optional)

By default, `SMTP_HOST` isn't set, so digest emails are just printed to the
console (`[email] SMTP not configured - would have sent to ...`) — the app
runs fine either way. To send real emails, set these environment variables
before running `python app.py`:

```bash
export SMTP_HOST=smtp.gmail.com        # or your provider's SMTP host
export SMTP_PORT=587
export SMTP_USERNAME=you@gmail.com
export SMTP_PASSWORD=your-app-password  # use an app password, not your real password
export SMTP_USE_TLS=true
export SMTP_FROM=you@gmail.com
```

This has been tested against a real SMTP connection and correctly sends a
plain-text digest listing new postings by category plus top picks with apply
links. Toggle alerts on/off and send a test digest from the Profile page.

Copy `.env.example` to `.env` and fill it in if you'd rather not `export`
these every time - `config.py` loads `.env` automatically via `python-dotenv`.

---

## Before you consider this "done"

Running locally for yourself, this is ready as-is - debug mode is off by
default, sessions are hardened, and rate limiting/CSRF are already on. A few
things worth doing only if you deploy this somewhere else can reach it:

- **Set a real `SECRET_KEY`** in `.env`. Without one, the app generates a
  random key each time it starts, which means everyone gets logged out on
  every restart - fine for local use, but you'll want a stable key for
  anything long-running.
- **Use a production WSGI server** instead of Flask's built-in dev server:
  ```bash
  pip install gunicorn        # or waitress on Windows
  gunicorn -w 2 -b 0.0.0.0:5000 app:app
  ```
- **Swap SQLite for Postgres** if more than one person will use it at once -
  SQLite is fine for a single local user but not great under concurrent load.
  Just change `DATABASE_URL` in `.env`/`config.py`.
- **Serve it over HTTPS.** `SESSION_COOKIE_SECURE` is on by default outside
  local dev, which means the session cookie won't be sent at all over plain
  HTTP once deployed - so you need TLS (a reverse proxy like Caddy/nginx, or
  your host's built-in HTTPS) for login to work anywhere but localhost.
- **Add basic account protections** if this becomes multi-user - things like
  email verification aren't in scope here (rate-limiting and CSRF already
  are - see Security below).

---

## Security

This app has been hardened against common web app vulnerabilities (the OWASP
Top 10 categories), and every item below was tested against a running
instance, not just written and assumed correct:

- **CSRF** - every state-changing form (save/unsave, delete, add job,
  profile, resume upload, alert toggles, login, register) requires a valid
  per-session CSRF token (Flask-WTF). Verified: a POST without a token gets
  rejected with 400.
- **Broken access control** - job postings track who added them
  (`created_by_id`). Only the creator can delete a posting; bundled sample
  data can't be deleted by anyone through the UI. Verified: a second account
  gets a 403 trying to delete another user's posting, and the posting
  survives; the original owner can still delete their own.
- **Open redirect** - the login page's `?next=` parameter is validated to be
  a same-site relative path before it's used, so a crafted login link can't
  bounce a user to an external phishing page right after they authenticate.
  Verified against `?next=https://evil.example/...` - it redirects to
  `/dashboard` instead.
- **Injection** - all database queries go through SQLAlchemy's parameterized
  query API (no raw SQL string building). Search/filter inputs also have
  `%`/`_` LIKE-wildcard characters escaped, so a search term can't be used to
  broaden a match pattern unexpectedly.
- **Stored link injection** - the "apply link" field on manually-added
  postings is restricted to `http(s)://` URLs server-side. Without this, a
  `javascript:` URI could be stored and would execute when another user
  clicked "Apply."
- **Authentication weaknesses** - passwords are hashed with Werkzeug's
  `generate_password_hash` (salted, not reversible); a 10-character minimum
  is enforced server-side; login/register/resume-upload/job-creation are all
  rate-limited (Flask-Limiter) to blunt brute-force and spam - verified by
  hammering `/login` and confirming it starts rejecting requests after the
  configured threshold; the session is cleared and regenerated on both login
  and registration to mitigate session fixation; registering with an
  already-used email returns the same generic message as other failures
  (no account-existence disclosure).
- **Session/cookie hardening** - `HttpOnly` (JS can't read the cookie),
  `SameSite=Lax` (blocks cross-site form submits from riding an
  authenticated session), and `Secure` (HTTPS-only) outside of local dev.
- **Security misconfiguration** - debug mode is off by default and only
  turns on if you explicitly set `FLASK_DEBUG=true`; `SECRET_KEY` is
  randomly generated per process if you don't set one, rather than
  defaulting to a hardcoded value; every response carries
  `X-Content-Type-Options`, `X-Frame-Options`, a restrictive
  `Content-Security-Policy`, `Referrer-Policy`, and (outside debug)
  `Strict-Transport-Security`.
- **Resource exhaustion / file upload abuse** - request bodies are capped at
  5 MB (`MAX_CONTENT_LENGTH`), resume uploads are restricted to `.pdf`/`.txt`
  by extension, and all text fields are length-capped server-side
  (independent of whatever a form's `maxlength` attribute allows, since
  that's client-side only).

### What's intentionally out of scope
This is a local, single-user-oriented app, so a few things a public
multi-tenant product would need aren't implemented: email verification,
CAPTCHA, audit logging, and a dependency vulnerability scan pipeline (run
`pip install pip-audit && pip-audit` periodically if you deploy this and
want that coverage). None of these affect running it locally for yourself.
