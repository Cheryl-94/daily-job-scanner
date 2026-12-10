import os


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


SEARCH_TERMS = [
    "Data Analyst",
    "Business Data Analyst",
    "BI Analyst",
    "Reporting Analyst",
    "Operations Analyst",
    "Risk Analyst",
    "Fraud Analyst",
    "Financial Data Analyst",
    "Analytics Consultant",
    "Business Intelligence Developer",
    "Junior Analytics Engineer",
    "Data Quality Analyst",
    "Decision Support Analyst",
    "Research Data Analyst",
    "Applied AI Analyst",
]

LOCATION = "Canada"
RESULTS_PER_SEARCH = _env_int("RESULTS_PER_SEARCH", 50)
HOURS_OLD = 72
JOBSPY_SITES = [
    site.strip()
    for site in os.getenv(
        "JOBSPY_SITES",
        "indeed,glassdoor,zip_recruiter,google",
    ).split(",")
    if site.strip()
]

ENABLE_JOBSPY_SEARCH = True
# freehire is off by default: many of its links point to postings that no longer open.
ENABLE_FREEHIRE_SEARCH = False
ENABLE_DIRECT_ATS_SEARCH = True
FREEHIRE_RESULTS_PER_SEARCH = _env_int("FREEHIRE_RESULTS_PER_SEARCH", 50)
FREEHIRE_POSTED_WITHIN_DAYS = 3
ATS_DIRECT_RESULTS_PER_COMPANY = _env_int("ATS_DIRECT_RESULTS_PER_COMPANY", 25)
MIN_COMPANY_CONFIDENCE_SCORE = 35

ALLOWED_LOCATIONS = [
    "canada",
    "ontario",
    "toronto",
    "ottawa",
    "kingston",
    "mississauga",
    "waterloo",
    "kitchener",
    "markham",
    "vancouver",
    "british columbia",
    "calgary",
    "edmonton",
    "alberta",
    "remote",
]

EXCLUDED_LOCATIONS = [
    "united states",
    "usa",
    "new york",
    "california",
    "texas",
    "india",
    "united kingdom",
    "australia",
]

KEEP_UNKNOWN_LOCATIONS = True

FIT_BASE_SCORE = 50

FIT_TARGET_TITLES = {
    "data analyst": 16,
    "business data analyst": 15,
    "bi analyst": 14,
    "reporting analyst": 13,
    "operations analyst": 12,
    "risk analyst": 12,
    "fraud analyst": 12,
    "financial data analyst": 12,
    "financial analyst": 10,
    "analytics consultant": 13,
    "business intelligence developer": 12,
    "junior analytics engineer": 12,
    "analytics engineer": 10,
    "data quality analyst": 12,
    "decision support analyst": 12,
    "research data analyst": 12,
    "research analyst": 10,
    "applied ai analyst": 12,
}

FIT_SKILLS = {
    "python": 12,
    "sql": 12,
    "machine learning": 10,
    "statistics": 10,
    "tableau": 8,
    "power bi": 8,
    "excel": 6,
    "dashboard": 6,
    "experiment": 6,
    "stakeholder": 5,
}

FIT_INDUSTRIES = {
    "fintech": 6,
    "saas": 6,
    "healthcare": 5,
    "ecommerce": 5,
    "ai": 4,
}

FIT_COMPANY_SIGNALS = {
    "hybrid": 4,
    "remote": 4,
    "growth": 3,
    "mentorship": 3,
    "cross-functional": 3,
}

FIT_PREFERRED_LOCATIONS = {
    "toronto": 10,
    "vancouver": 10,
    "waterloo": 8,
    "canada": 5,
    "remote": 6,
}

FIT_PREFERRED_COMPANIES = []

FIT_CONCERNS = [
    "commission only",
    "door to door",
    "cold call",
    "unpaid",
    "security clearance",
]
