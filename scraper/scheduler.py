"""
Background scheduling. Now that postings are added manually (no scraper),
the only recurring job is the daily email digest.
"""
from apscheduler.schedulers.background import BackgroundScheduler

from scraper.email_alerts import send_daily_digests


def start_scheduler(app):
    """Kick off an APScheduler background job that sends the email digest
    once a day. Safe to call even if SMTP isn't configured (see
    scraper/email_alerts.py - it just logs instead of sending)."""
    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(lambda: send_daily_digests(app), "interval", hours=24, id="email_digest_job")
    scheduler.start()
    return scheduler
