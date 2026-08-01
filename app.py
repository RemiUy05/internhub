import datetime
import os
from urllib.parse import urlparse

from flask import Flask, render_template, redirect, url_for, request, flash, session, abort
from flask_login import (
    login_user, logout_user, login_required, current_user,
)
from flask_wtf.csrf import generate_csrf
from markupsafe import Markup
from sqlalchemy import or_

from config import Config, BASE_DIR, DEBUG
from extensions import db, login_manager, csrf, limiter
from models import User, Job, JobCategory, SavedJob, AppliedJob, CATEGORY_LABELS
from scraper.classify import SKILL_KEYWORDS
from scraper.scheduler import start_scheduler
from scraper.resume import extract_text_from_pdf, extract_resume_skills
from scraper.email_alerts import send_daily_digests, _digest_for_user
from scraper.jobs_service import create_or_update_job
from scraper.seed_data import seed_database


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(os.path.join(BASE_DIR, "database"), exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    with app.app_context():
        db.create_all()
        seed_database(app)

    register_routes(app)
    register_security_headers(app)

    app.jinja_env.globals["csrf_field"] = lambda: Markup(
        f'<input type="hidden" name="csrf_token" value="{generate_csrf()}">'
    )

    return app


def register_security_headers(app):
    """Defense-in-depth response headers. These don't replace input
    validation/escaping but limit what an attacker can do if something
    slips through (clickjacking, MIME sniffing, cross-site leakage, etc.)."""

    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        # Google Fonts is the only external origin the app loads from.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "script-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )
        if not DEBUG:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def is_safe_redirect(target):
    """Only allow redirecting to a same-site relative path. Without this,
    ?next=https://evil.example.com on the login page would let an attacker
    send a legitimate-looking InternHub login link that bounces the user
    to a phishing site right after they authenticate."""
    if not target:
        return False
    if not target.startswith("/") or target.startswith("//"):
        return False
    parsed = urlparse(target)
    return not parsed.netloc and not parsed.scheme


def escape_like(value):
    """Escape SQL LIKE wildcards (% and _) in user-supplied search input so
    'a%b' is treated as a literal string, not a wildcard pattern. Prevents
    surprising/overly-broad matches and mild pattern-based DoS via a
    crafted search term."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def register_routes(app):

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    # ---------- Auth ----------

    @app.route("/register", methods=["GET", "POST"])
    @limiter.limit("10 per hour")
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()[:120]
            school = request.form.get("school", "").strip()[:200]
            major = request.form.get("major", "").strip()[:200]
            grad_year = request.form.get("grad_year", "").strip()
            email = request.form.get("email", "").strip().lower()[:200]
            password = request.form.get("password", "")

            if not name or not email or not password:
                flash("Name, email, and password are required.", "error")
                return render_template("register.html")

            if "@" not in email or "." not in email.split("@")[-1]:
                flash("Enter a valid email address.", "error")
                return render_template("register.html")

            if len(password) < 10:
                flash("Password must be at least 10 characters.", "error")
                return render_template("register.html")

            if User.query.filter_by(email=email).first():
                # Same message as a real failure below - don't reveal
                # whether an account exists to an unauthenticated caller.
                flash("Couldn't create that account. Try logging in instead.", "error")
                return render_template("register.html")

            user = User(
                name=name,
                school=school,
                major=major,
                grad_year=int(grad_year) if grad_year.isdigit() else None,
                email=email,
                pref_swe="swe" in request.form.getlist("interests"),
                pref_ai="ai" in request.form.getlist("interests"),
                pref_cyber="cyber" in request.form.getlist("interests"),
                pref_data="data" in request.form.getlist("interests"),
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

            session.clear()  # fresh session on account creation, not reused
            login_user(user)
            flash(f"Welcome to InternHub, {user.name.split()[0]}!", "success")
            return redirect(url_for("dashboard"))

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit("10 per minute")
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter_by(email=email).first()

            if user and user.check_password(password):
                session.clear()  # rotate session on login (mitigates session fixation)
                login_user(user)
                next_page = request.args.get("next")
                if is_safe_redirect(next_page):
                    return redirect(next_page)
                return redirect(url_for("dashboard"))

            flash("Invalid email or password.", "error")

        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("login"))

    # ---------- Dashboard ----------

    @app.route("/dashboard")
    @login_required
    def dashboard():
        counts = {}
        for code in CATEGORY_LABELS:
            counts[code] = (
                db.session.query(JobCategory)
                .filter(JobCategory.category == code)
                .count()
            )

        preferred = current_user.preferred_categories()
        applied_ids = {a.job_id for a in current_user.applied_jobs}
        saved_ids = {s.job_id for s in current_user.saved_jobs}

        recommended = []
        if preferred:
            recommended = (
                Job.query.join(JobCategory)
                .filter(JobCategory.category.in_(preferred))
                .filter(~Job.id.in_(applied_ids) if applied_ids else True)
                .order_by(Job.date_posted.desc())
                .distinct()
                .limit(12)
                .all()
            )

        return render_template(
            "dashboard.html",
            counts=counts,
            labels=CATEGORY_LABELS,
            recommended=recommended,
            saved_ids=saved_ids,
            total_jobs=Job.query.count(),
        )

    # ---------- Jobs / filtering ----------

    @app.route("/jobs")
    @login_required
    def jobs():
        query = Job.query

        selected_categories = request.args.getlist("category")
        location = request.args.get("location", "").strip()
        company = request.args.get("company", "").strip()
        posted_within = request.args.get("posted", "")
        search = request.args.get("q", "").strip()
        hide_applied = request.args.get("hide_applied", "1") == "1"

        if selected_categories:
            query = query.join(JobCategory).filter(JobCategory.category.in_(selected_categories)).distinct()

        if location:
            query = query.filter(Job.location.ilike(f"%{escape_like(location)}%", escape="\\"))

        if company:
            query = query.filter(Job.company.ilike(f"%{escape_like(company)}%", escape="\\"))

        if search:
            like = f"%{escape_like(search)}%"
            query = query.filter(or_(
                Job.title.ilike(like, escape="\\"),
                Job.company.ilike(like, escape="\\"),
                Job.description.ilike(like, escape="\\"),
            ))

        if posted_within == "24h":
            cutoff = datetime.datetime.utcnow() - datetime.timedelta(hours=24)
            query = query.filter(Job.date_posted >= cutoff)
        elif posted_within == "week":
            cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=7)
            query = query.filter(Job.date_posted >= cutoff)
        elif posted_within == "month":
            cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=30)
            query = query.filter(Job.date_posted >= cutoff)

        applied_ids = {a.job_id for a in current_user.applied_jobs}
        if hide_applied and applied_ids:
            query = query.filter(~Job.id.in_(applied_ids))

        job_list = query.order_by(Job.date_posted.desc()).limit(300).all()
        saved_ids = {s.job_id for s in current_user.saved_jobs}

        return render_template(
            "jobs.html",
            jobs=job_list,
            labels=CATEGORY_LABELS,
            selected_categories=selected_categories,
            location=location,
            company=company,
            posted_within=posted_within,
            search=search,
            saved_ids=saved_ids,
            applied_ids=applied_ids,
            hide_applied=hide_applied,
        )

    # ---------- Save / hide actions ----------

    @app.route("/jobs/<int:job_id>/save", methods=["POST"])
    @login_required
    def save_job(job_id):
        if not SavedJob.query.filter_by(user_id=current_user.id, job_id=job_id).first():
            db.session.add(SavedJob(user_id=current_user.id, job_id=job_id))
            db.session.commit()
        return redirect(request.referrer or url_for("jobs"))

    @app.route("/jobs/<int:job_id>/unsave", methods=["POST"])
    @login_required
    def unsave_job(job_id):
        SavedJob.query.filter_by(user_id=current_user.id, job_id=job_id).delete()
        db.session.commit()
        return redirect(request.referrer or url_for("jobs"))

    @app.route("/jobs/<int:job_id>/apply", methods=["POST"])
    @login_required
    def mark_applied(job_id):
        if not AppliedJob.query.filter_by(user_id=current_user.id, job_id=job_id).first():
            db.session.add(AppliedJob(user_id=current_user.id, job_id=job_id))
            db.session.commit()
        return redirect(request.referrer or url_for("jobs"))

    @app.route("/saved")
    @login_required
    def saved():
        saved_jobs = [s.job for s in current_user.saved_jobs.all()]
        return render_template("saved.html", jobs=saved_jobs, labels=CATEGORY_LABELS)

    # ---------- Profile ----------

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        if request.method == "POST":
            current_user.school = request.form.get("school", "").strip()
            current_user.major = request.form.get("major", "").strip()
            grad_year = request.form.get("grad_year", "").strip()
            current_user.grad_year = int(grad_year) if grad_year.isdigit() else None
            interests = request.form.getlist("interests")
            current_user.pref_swe = "swe" in interests
            current_user.pref_ai = "ai" in interests
            current_user.pref_cyber = "cyber" in interests
            current_user.pref_data = "data" in interests
            db.session.commit()
            flash("Profile updated.", "success")
        return render_template("profile.html")

    # ---------- Company page ----------

    @app.route("/company/<company_name>")
    @login_required
    def company_page(company_name):
        job_list = Job.query.filter(Job.company.ilike(escape_like(company_name), escape="\\")).order_by(Job.date_posted.desc()).all()
        return render_template("jobs.html", jobs=job_list, labels=CATEGORY_LABELS,
                                selected_categories=[], location="", company=company_name,
                                posted_within="", search="", saved_ids={s.job_id for s in current_user.saved_jobs},
                                applied_ids={a.job_id for a in current_user.applied_jobs}, hide_applied=False)

    # ---------- Skill trends ----------

    @app.route("/trends")
    @login_required
    def trends():
        all_jobs = Job.query.all()
        total = len(all_jobs) or 1
        skill_counts = {skill: 0 for skill in SKILL_KEYWORDS}
        for job in all_jobs:
            text = f"{job.title} {job.description}".lower()
            for skill in SKILL_KEYWORDS:
                if skill.lower() in text:
                    skill_counts[skill] += 1

        skill_percentages = sorted(
            [(skill, round(count / total * 100, 1)) for skill, count in skill_counts.items() if count > 0],
            key=lambda x: x[1], reverse=True
        )[:15]

        return render_template("trends.html", skill_percentages=skill_percentages, total=total)

    # ---------- Resume match ----------

    @app.route("/resume", methods=["GET", "POST"])
    @login_required
    @limiter.limit("20 per hour")
    def resume():
        if request.method == "POST":
            pasted_text = request.form.get("resume_text", "").strip()[:20000]
            uploaded = request.files.get("resume_file")

            text = ""
            filename = None
            ALLOWED_EXTS = (".pdf", ".txt")

            if uploaded and uploaded.filename:
                filename = uploaded.filename[:300]
                lower_name = filename.lower()
                if not lower_name.endswith(ALLOWED_EXTS):
                    flash("Only .pdf or .txt resumes are supported.", "error")
                    return redirect(url_for("resume"))
                if lower_name.endswith(".pdf"):
                    try:
                        text = extract_text_from_pdf(uploaded.read())
                    except Exception:
                        flash("Couldn't read that PDF. Try pasting the text instead.", "error")
                        return redirect(url_for("resume"))
                else:
                    text = uploaded.read().decode("utf-8", errors="ignore")
            elif pasted_text:
                text = pasted_text
            else:
                flash("Upload a resume file or paste your resume text.", "error")
                return redirect(url_for("resume"))

            text = text[:50000]  # cap what we run keyword matching over

            skills = extract_resume_skills(text)
            if not skills:
                flash("Didn't recognize any known skills in that text - try pasting more of your resume.", "error")
                return redirect(url_for("resume"))

            current_user.resume_skills = ",".join(skills)
            current_user.resume_filename = filename
            current_user.resume_uploaded_at = datetime.datetime.utcnow()
            db.session.commit()
            flash(f"Resume processed - found {len(skills)} recognized skills.", "success")
            return redirect(url_for("resume"))

        matches = []
        if current_user.resume_skills:
            resume_skills = current_user.resume_skill_list()
            scored = []
            for job in Job.query.order_by(Job.date_posted.desc()).limit(300).all():
                pct = job.match_percent(resume_skills)
                if pct is not None:
                    scored.append((pct, job))
            scored.sort(key=lambda x: x[0], reverse=True)
            matches = scored[:12]

        return render_template("resume.html", matches=matches, labels=CATEGORY_LABELS)

    # ---------- Email alert preferences / manual test ----------

    @app.route("/alerts/toggle", methods=["POST"])
    @login_required
    def toggle_alerts():
        current_user.email_alerts_enabled = not current_user.email_alerts_enabled
        db.session.commit()
        flash(
            "Email alerts enabled." if current_user.email_alerts_enabled else "Email alerts disabled.",
            "success",
        )
        return redirect(url_for("profile"))

    @app.route("/alerts/send-test", methods=["POST"])
    @login_required
    def send_test_alert():
        subject, body, has_content = _digest_for_user(current_user)
        if not has_content:
            flash("No new matching postings since your last alert - nothing to send yet.", "info")
            return redirect(url_for("profile"))
        from scraper.email_alerts import _send_email
        sent = _send_email(app, current_user.email, subject, body)
        if sent:
            flash(f"Test digest sent to {current_user.email}.", "success")
        else:
            flash("SMTP isn't configured, so the email was only logged to the console (see README).", "info")
        return redirect(url_for("profile"))

    # ---------- Manually add / remove postings ----------

    @app.route("/jobs/new", methods=["GET", "POST"])
    @login_required
    @limiter.limit("30 per hour")
    def new_job():
        if request.method == "POST":
            company = request.form.get("company", "").strip()
            title = request.form.get("title", "").strip()
            location = request.form.get("location", "").strip() or "Not specified"
            description = request.form.get("description", "").strip()
            apply_link = request.form.get("apply_link", "").strip()
            season = request.form.get("season", "").strip() or "Summer 2027"
            remote = request.form.get("remote") == "on"

            if not company or not title:
                flash("Company and title are required.", "error")
                return render_template("job_new.html", form=request.form)

            job, created = create_or_update_job(
                company=company, title=title, location=location, description=description,
                apply_link=apply_link, season=season, remote=remote,
                source=f"added-by-user:{current_user.id}", created_by_id=current_user.id,
            )
            flash(
                f"Added {job.title} at {job.company}."
                if created else f"Updated existing posting for {job.title} at {job.company}.",
                "success",
            )
            return redirect(url_for("jobs"))

        return render_template("job_new.html", form={})

    @app.route("/jobs/<int:job_id>/delete", methods=["POST"])
    @login_required
    def delete_job(job_id):
        job = Job.query.get_or_404(job_id)

        # Authorization check: only the person who added a posting can
        # remove it. Bundled sample data has created_by_id=None, so nobody
        # can delete it through the UI - otherwise any single user could
        # wipe out postings everyone else added or the whole sample set.
        if job.created_by_id != current_user.id:
            abort(403)

        SavedJob.query.filter_by(job_id=job_id).delete()
        AppliedJob.query.filter_by(job_id=job_id).delete()
        JobCategory.query.filter_by(job_id=job_id).delete()
        db.session.delete(job)
        db.session.commit()
        flash(f"Removed {job.title} at {job.company}.", "success")
        return redirect(request.referrer or url_for("jobs"))


app = create_app()

if __name__ == "__main__":
    start_scheduler(app)
    if DEBUG:
        print("[!] Running with FLASK_DEBUG=true - do not use this outside local development.")
    app.run(debug=DEBUG, host="0.0.0.0", port=5000)
