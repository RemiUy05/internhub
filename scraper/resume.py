"""
Resume parsing: extract raw text from an uploaded resume (PDF or plain
text / pasted text), then reuse the existing skill keyword list to figure
out which skills the person already has. Deliberately simple - this is a
keyword scan, not real NLP, so results are a starting point, not gospel.
"""
import io

from pypdf import PdfReader

from scraper.classify import extract_skills


def extract_text_from_pdf(file_bytes):
    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)


def extract_resume_skills(text):
    """Returns a sorted list of skill names found in the resume text."""
    return sorted(set(extract_skills("", text)))
