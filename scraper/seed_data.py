"""
Static sample postings bundled with the app so the dashboard isn't empty on
first run. No network calls - this is just realistic placeholder data.
Add your own real postings via the "Add a job" form in the app once it's
running; this seed only fires once, when the jobs table is empty.
"""
import datetime


def _days_ago(n):
    return datetime.datetime.utcnow() - datetime.timedelta(days=n)


SAMPLE_JOBS = [
    {
        "company": "Anthropic", "title": "Software Engineer Intern",
        "location": "San Francisco, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://www.anthropic.com/careers",
        "description": "Build backend systems and APIs in Python and Go. Distributed systems experience a plus.",
        "date_posted": _days_ago(1),
    },
    {
        "company": "Google", "title": "Software Engineering Intern",
        "location": "Mountain View, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://careers.google.com/students/",
        "description": "Full stack development across Google products. Python, C++, or Java experience.",
        "date_posted": _days_ago(2),
    },
    {
        "company": "Microsoft", "title": "Machine Learning Software Engineer Intern",
        "location": "Redmond, WA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://careers.microsoft.com/students/",
        "description": "Work on machine learning infrastructure and deep learning model deployment. Python, PyTorch, TensorFlow.",
        "date_posted": _days_ago(3),
    },
    {
        "company": "Netflix", "title": "Data Science Intern",
        "location": "Los Gatos, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://jobs.netflix.com/students-and-grads",
        "description": "Analyze streaming data using SQL and Python. Statistical modeling and A/B testing experience helpful.",
        "date_posted": _days_ago(4),
    },
    {
        "company": "CrowdStrike", "title": "Security Engineer Intern",
        "location": "Remote", "season": "Summer 2027", "remote": True,
        "apply_link": "https://www.crowdstrike.com/careers/",
        "description": "Support threat detection and cloud security tooling. Linux, Python, and networking fundamentals.",
        "date_posted": _days_ago(2),
    },
    {
        "company": "Palo Alto Networks", "title": "Cybersecurity Analyst Intern",
        "location": "Santa Clara, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://jobs.paloaltonetworks.com/en/students/",
        "description": "Assist the SOC team with threat analysis, penetration testing support, and security research.",
        "date_posted": _days_ago(6),
    },
    {
        "company": "Stripe", "title": "Full Stack Software Engineer Intern",
        "location": "New York, NY", "season": "Summer 2027", "remote": False,
        "apply_link": "https://stripe.com/jobs/university",
        "description": "Build frontend and backend features for Stripe's developer platform. React, TypeScript, Ruby.",
        "date_posted": _days_ago(1),
    },
    {
        "company": "OpenAI", "title": "AI Research Engineer Intern",
        "location": "San Francisco, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://openai.com/careers/",
        "description": "Research and build large language model training infrastructure. Deep learning, PyTorch, distributed systems.",
        "date_posted": _days_ago(3),
    },
    {
        "company": "Databricks", "title": "Data Engineering Intern",
        "location": "San Francisco, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://www.databricks.com/company/careers/university-recruiting",
        "description": "Build data pipelines with Spark and SQL. Experience with data engineering and analytics preferred.",
        "date_posted": _days_ago(5),
    },
    {
        "company": "Amazon", "title": "Software Development Engineer Intern",
        "location": "Seattle, WA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://www.amazon.jobs/en/teams/internships-for-students",
        "description": "Design and build backend services at scale. Java, AWS, and distributed systems experience valued.",
        "date_posted": _days_ago(4),
    },
    {
        "company": "Bloomberg", "title": "Quantitative Data Science Intern",
        "location": "New York, NY", "season": "Summer 2027", "remote": False,
        "apply_link": "https://careers.bloomberg.com/students",
        "description": "Apply statistical and quantitative analysis to financial market data. Python, SQL, and statistics.",
        "date_posted": _days_ago(7),
    },
    {
        "company": "GitHub", "title": "Backend Software Engineer Intern",
        "location": "Remote", "season": "Summer 2027", "remote": True,
        "apply_link": "https://github.com/about/careers",
        "description": "Build APIs and platform services powering GitHub. Ruby, Go, or Python experience.",
        "date_posted": _days_ago(2),
    },
    {
        "company": "IBM", "title": "Cloud Security Engineering Intern",
        "location": "Austin, TX", "season": "Summer 2027", "remote": False,
        "apply_link": "https://www.ibm.com/careers/students",
        "description": "Support cloud security architecture, IAM policy design, and vulnerability assessments.",
        "date_posted": _days_ago(8),
    },
    {
        "company": "Meta", "title": "Research Scientist Intern - Computer Vision",
        "location": "Menlo Park, CA", "season": "Summer 2027", "remote": False,
        "apply_link": "https://www.metacareers.com/students",
        "description": "Research computer vision and NLP models for production ML systems. Deep learning, research background.",
        "date_posted": _days_ago(1),
    },
    {
        "company": "Palantir", "title": "Forward Deployed Software Engineer Intern",
        "location": "Denver, CO", "season": "Summer 2027", "remote": False,
        "apply_link": "https://www.palantir.com/careers/",
        "description": "Full stack engineering embedded with customers. Python, React, data pipelines.",
        "date_posted": _days_ago(5),
    },
]


def seed_database(app):
    """Load the bundled sample postings into the DB, classifying each one.
    Only meant to run once, when the jobs table is empty - see app.py."""
    from models import Job
    from scraper.jobs_service import create_or_update_job

    with app.app_context():
        if Job.query.count() > 0:
            return 0

        created = 0
        for p in SAMPLE_JOBS:
            _, was_created = create_or_update_job(
                company=p["company"], title=p["title"], location=p["location"],
                description=p["description"], apply_link=p["apply_link"],
                season=p["season"], remote=p["remote"], date_posted=p["date_posted"],
                source="sample-data",
            )
            if was_created:
                created += 1

        print(f"[seed] Loaded {created} sample postings to get you started.")
        return created
