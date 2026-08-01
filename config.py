import datetime
import os
import secrets

from dotenv import load_dotenv

load_dotenv()  # loads .env if present; no-op otherwise

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# True only when explicitly enabled - never defaults to on. This gates both
# Flask debug mode (app.py) and whether we require secure (HTTPS-only) cookies.
DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"


class Config:
    # If SECRET_KEY isn't set, generate a random one per-process instead of
    # using a hardcoded default. This means sessions won't survive a
    # restart unless you set SECRET_KEY yourself, which is the safer
    # failure mode for anything reachable outside your own machine - it
    # forces you to consciously set a real key before deploying.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'database', 'jobs.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ---------- Session / cookie hardening ----------
    SESSION_COOKIE_HTTPONLY = True          # JS (and thus XSS) can't read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"         # blocks cross-site form submits from riding the cookie
    SESSION_COOKIE_SECURE = not DEBUG       # cookie only sent over HTTPS outside local dev
    PERMANENT_SESSION_LIFETIME = datetime.timedelta(hours=12)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # ---------- Upload / request size limits (DoS mitigation) ----------
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB - plenty for a resume PDF

    # ---------- Rate limiting ----------
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")

    # Email alerts (optional). Leave SMTP_HOST unset to disable sending -
    # the app will log what it would have sent instead of erroring.
    SMTP_HOST = os.environ.get("SMTP_HOST")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
    SMTP_FROM = os.environ.get("SMTP_FROM", "internhub@example.com")
