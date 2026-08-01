import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db

# Categories we support. Keep in one place so templates/routes/classifier agree.
CATEGORIES = ["swe", "ai", "cyber", "data"]

CATEGORY_LABELS = {
    "swe": "Software Engineering",
    "ai": "AI / ML",
    "cyber": "Cybersecurity",
    "data": "Data Science",
}


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    school = db.Column(db.String(200))
    major = db.Column(db.String(200))
    grad_year = db.Column(db.Integer)
    email = db.Column(db.String(200), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    # Preferences - which categories the user wants to see recommended
    pref_swe = db.Column(db.Boolean, default=True)
    pref_ai = db.Column(db.Boolean, default=True)
    pref_cyber = db.Column(db.Boolean, default=True)
    pref_data = db.Column(db.Boolean, default=True)

    # Resume match: comma-separated list of skills extracted from the resume
    resume_skills = db.Column(db.Text)
    resume_filename = db.Column(db.String(300))
    resume_uploaded_at = db.Column(db.DateTime)

    # Email alerts
    email_alerts_enabled = db.Column(db.Boolean, default=True)
    last_alert_at = db.Column(db.DateTime)

    def resume_skill_list(self):
        if not self.resume_skills:
            return []
        return [s for s in self.resume_skills.split(",") if s]

    saved_jobs = db.relationship("SavedJob", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    applied_jobs = db.relationship("AppliedJob", backref="user", lazy="dynamic", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def preferred_categories(self):
        prefs = []
        if self.pref_swe:
            prefs.append("swe")
        if self.pref_ai:
            prefs.append("ai")
        if self.pref_cyber:
            prefs.append("cyber")
        if self.pref_data:
            prefs.append("data")
        return prefs


class Job(db.Model):
    __tablename__ = "jobs"

    id = db.Column(db.Integer, primary_key=True)
    company = db.Column(db.String(200), nullable=False, index=True)
    title = db.Column(db.String(300), nullable=False)
    location = db.Column(db.String(200))
    description = db.Column(db.Text)  # raw text used for classification/skill extraction
    apply_link = db.Column(db.String(500))
    date_posted = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    source = db.Column(db.String(200))
    season = db.Column(db.String(50), default="Summer 2026")
    remote = db.Column(db.Boolean, default=False)

    # Used for duplicate detection: sha256(company+title+location), lowercased/normalized
    dedup_hash = db.Column(db.String(64), unique=True, index=True)

    # Who added this posting. Null for bundled sample data - which means
    # nobody can delete it via the UI, so the sample set can't be wiped out
    # by any single logged-in user (see delete_job's authorization check).
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    categories = db.relationship("JobCategory", backref="job", lazy="joined", cascade="all, delete-orphan")

    def category_list(self):
        return [c.category for c in self.categories]

    def skill_list(self):
        from scraper.classify import extract_skills  # lazy import, avoids circular import
        return extract_skills(self.title, self.description or "")

    def match_percent(self, resume_skills):
        """% of this job's mentioned skills that also appear in resume_skills."""
        job_skills = set(self.skill_list())
        if not job_skills:
            return None
        resume_set = set(resume_skills)
        matched = job_skills & resume_set
        return round(len(matched) / len(job_skills) * 100)

    def missing_skills(self, resume_skills):
        job_skills = set(self.skill_list())
        return sorted(job_skills - set(resume_skills))


class JobCategory(db.Model):
    """Many-to-many: one job can belong to multiple categories (e.g. SWE + AI)."""
    __tablename__ = "job_categories"

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    category = db.Column(db.String(20), nullable=False, index=True)

    __table_args__ = (db.UniqueConstraint("job_id", "category", name="uq_job_category"),)


class SavedJob(db.Model):
    __tablename__ = "saved_jobs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    saved_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    job = db.relationship("Job")

    __table_args__ = (db.UniqueConstraint("user_id", "job_id", name="uq_user_saved_job"),)


class AppliedJob(db.Model):
    __tablename__ = "applied_jobs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    applied_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    job = db.relationship("Job")

    __table_args__ = (db.UniqueConstraint("user_id", "job_id", name="uq_user_applied_job"),)
