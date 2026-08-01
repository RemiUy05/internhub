"""
Logic for creating/updating job postings - used by the manual "Add a job"
form and by the sample-data seeder. Runs every posting through the keyword
classifier so categorization stays automatic even without a scraper, and
validates/clamps input server-side regardless of what the form allowed.
"""
import datetime
import hashlib
import re
from urllib.parse import urlparse

from extensions import db
from models import Job, JobCategory
from scraper.classify import classify

# Match the DB column sizes in models/__init__.py - enforced here too so a
# too-long value gets a clean, deliberate cap instead of relying on SQLite
# (which doesn't actually enforce VARCHAR lengths) or crashing later.
MAX_LENGTHS = {
    "company": 200,
    "title": 300,
    "location": 200,
    "season": 50,
    "apply_link": 500,
    "description": 5000,  # generous but bounded, since this feeds several features
}

ALLOWED_URL_SCHEMES = {"http", "https"}


def make_dedup_hash(company, title, location):
    normalized = f"{company}|{title}|{location}".strip().lower()
    normalized = re.sub(r"\s+", " ", normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def sanitize_apply_link(url):
    """Only allow http(s) links. This blocks javascript:, data:, file:, etc.
    URI schemes from being stored and later rendered as an href - those
    would execute in the viewer's browser on click if left unchecked."""
    url = (url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_URL_SCHEMES:
        return ""
    return url[:MAX_LENGTHS["apply_link"]]


def _clamp(value, field):
    return (value or "")[:MAX_LENGTHS[field]]


def create_or_update_job(company, title, location, description="", apply_link="",
                          season="", remote=False, date_posted=None, source="manual",
                          created_by_id=None):
    """Upsert a job posting by (company, title, location) hash, auto-classify
    it, and return (job, created: bool). All text fields are length-capped
    and apply_link is scheme-validated before anything touches the DB."""
    company = _clamp(company, "company")
    title = _clamp(title, "title")
    location = _clamp(location, "location")
    season = _clamp(season, "season") or "Summer 2027"
    description = _clamp(description, "description")
    apply_link = sanitize_apply_link(apply_link)

    date_posted = date_posted or datetime.datetime.utcnow()
    dedup_hash = make_dedup_hash(company, title, location)

    existing = Job.query.filter_by(dedup_hash=dedup_hash).first()
    if existing:
        existing.description = description or existing.description
        existing.apply_link = apply_link or existing.apply_link
        existing.season = season or existing.season
        existing.remote = remote
        job = existing
        created = False
    else:
        job = Job(
            company=company, title=title, location=location, description=description,
            apply_link=apply_link, season=season, remote=remote,
            date_posted=date_posted, source=source, dedup_hash=dedup_hash,
            created_by_id=created_by_id,
        )
        db.session.add(job)
        db.session.flush()
        created = True

    JobCategory.query.filter_by(job_id=job.id).delete()
    for cat in classify(title, description):
        db.session.add(JobCategory(job_id=job.id, category=cat))

    db.session.commit()
    return job, created
