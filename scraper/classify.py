"""
Keyword-based classifier. A job is NOT forced into a single category -
if a title/description matches multiple category keyword lists, it gets
tagged with all of them (e.g. "Machine Learning Software Engineer Intern"
becomes both SWE and AI).
"""

KEYWORDS = {
    "swe": [
        "software engineer", "software developer", "backend", "back-end", "back end",
        "frontend", "front-end", "front end", "full stack", "fullstack", "full-stack",
        "platform", "systems engineer", "application engineer", "developer",
        "web developer", "mobile developer", "ios engineer", "android engineer",
    ],
    "cyber": [
        "cybersecurity", "cyber security", "security", "information security",
        "security analyst", "security engineer", "application security",
        "cloud security", "iam", "soc analyst", "grc", "penetration testing",
        "pentest", "threat", "infosec",
    ],
    "ai": [
        "machine learning", " ml ", "ml engineer", "ai", "llm", "deep learning",
        "computer vision", "nlp", "natural language processing", "research engineer",
        "artificial intelligence", "generative ai", "genai",
    ],
    "data": [
        "data science", "data scientist", "data analyst", "analytics",
        "business intelligence", "data engineering", "data engineer",
        "statistical", "quantitative", "quant researcher",
    ],
}

# Common tech skills we scan for in descriptions/titles, used for the
# "skill trends" feature.
SKILL_KEYWORDS = [
    "Python", "Java", "C++", "JavaScript", "TypeScript", "React", "Node",
    "SQL", "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Go", "Rust",
    "Distributed Systems", "Linux", "Git", "REST", "GraphQL", "TensorFlow",
    "PyTorch", "Spark", "Kafka", "CI/CD", "Terraform",
]


def classify(title, description=""):
    """Return a list of category codes (subset of swe/ai/cyber/data) that
    match the given title + description. A job can match more than one."""
    text = f" {title} {description} ".lower()
    matched = []
    for category, keywords in KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                matched.append(category)
                break
    return matched


def extract_skills(title, description=""):
    """Very lightweight skill extraction by keyword matching - used for
    the skill trends view and (future) resume matching."""
    text = f" {title} {description} "
    found = []
    for skill in SKILL_KEYWORDS:
        if skill.lower() in text.lower():
            found.append(skill)
    return found
