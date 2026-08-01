"""
Sends daily email digests: "5 new Software Engineering internships, 2 AI
internships, 1 Cybersecurity internship" style summaries, based on postings
added since the user's last alert and matching their preferred categories.

Configure via environment variables (see config.py / README):
  SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_USE_TLS, SMTP_FROM

If SMTP_HOST is not set, sends are skipped with a log line instead of
raising - so the app runs fine without email configured.
"""
import datetime
import smtplib
from email.mime.text import MIMEText

from extensions import db
from models import User, Job, JobCategory, CATEGORY_LABELS


def _send_email(app, to_addr, subject, body):
    host = app.config.get("SMTP_HOST")
    if not host:
        print(f"[email] SMTP not configured - would have sent to {to_addr}: {subject}")
        return False

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = app.config.get("SMTP_FROM", "internhub@example.com")
    msg["To"] = to_addr

    port = app.config.get("SMTP_PORT", 587)
    use_tls = app.config.get("SMTP_USE_TLS", True)
    username = app.config.get("SMTP_USERNAME")
    password = app.config.get("SMTP_PASSWORD")

    with smtplib.SMTP(host, port, timeout=15) as server:
        if use_tls:
            server.starttls()
        if username and password:
            server.login(username, password)
        server.sendmail(msg["From"], [to_addr], msg.as_string())
    return True


def _digest_for_user(user):
    """Returns (subject, body, has_content) for one user's digest based on
    jobs posted since their last alert."""
    since = user.last_alert_at or (datetime.datetime.utcnow() - datetime.timedelta(days=1))
    preferred = user.preferred_categories()

    if not preferred:
        return None, None, False

    new_jobs = (
        Job.query.join(JobCategory)
        .filter(JobCategory.category.in_(preferred))
        .filter(Job.date_posted >= since)
        .distinct()
        .all()
    )

    if not new_jobs:
        return None, None, False

    counts = {}
    for job in new_jobs:
        for cat in job.category_list():
            if cat in preferred:
                counts[cat] = counts.get(cat, 0) + 1

    lines = [f"Hi {user.name.split()[0]},", "", "New internships matching your interests:"]
    for code, count in sorted(counts.items(), key=lambda x: -x[1]):
        lines.append(f"  {count} {CATEGORY_LABELS[code]} internship{'s' if count != 1 else ''}")

    lines.append("")
    lines.append("Top picks:")
    for job in new_jobs[:8]:
        lines.append(f"  - {job.title} at {job.company} ({job.location})")
        if job.apply_link:
            lines.append(f"    {job.apply_link}")

    lines.append("")
    lines.append("Log in to InternHub to see all of them and save your favorites.")

    subject = f"InternHub: {len(new_jobs)} new internship{'s' if len(new_jobs) != 1 else ''} for you"
    return subject, "\n".join(lines), True


def send_daily_digests(app):
    """Send a digest email to every opted-in user who has new matching
    postings since their last alert. Returns the number of emails sent."""
    with app.app_context():
        sent = 0
        users = User.query.filter_by(email_alerts_enabled=True).all()
        for user in users:
            subject, body, has_content = _digest_for_user(user)
            if not has_content:
                continue
            try:
                _send_email(app, user.email, subject, body)
                sent += 1
            except Exception as e:
                print(f"[email] Failed to send to {user.email}: {e}")
                continue
            user.last_alert_at = datetime.datetime.utcnow()

        db.session.commit()
        print(f"[email] Daily digest complete: {sent} email(s) sent")
        return sent
