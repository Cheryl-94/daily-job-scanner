from __future__ import annotations

import re
from urllib.parse import urlparse

import pandas as pd

from config import MIN_COMPANY_CONFIDENCE_SCORE
from company_directory import match_company_profile, normalize_domain


TIER_A_COMPANIES = {
    "microsoft", "amazon", "google", "apple", "meta", "shopify",
    "rbc", "royal bank of canada", "td", "td bank", "bmo",
    "bank of montreal", "scotiabank", "cibc", "deloitte", "pwc",
    "ey", "kpmg", "accenture", "telus", "rogers", "bell",
    "manulife", "sun life", "intact", "loblaw", "canadian tire",
    "government of canada", "bank of canada", "university of toronto",
    "university of british columbia", "university of waterloo",
}

SUSPICIOUS_COMPANY_TERMS = [
    "staffing", "recruiting", "recruitment", "employment agency",
    "headhunter", "talent solutions", "solutions staffing", "jobgether",
    "dice", "motion recruitment", "robert half", "randstad", "teksystems",
    "procom", "hays", "adecco", "express employment", "aerotek",
]

KNOWN_ATS_TYPES = {
    "greenhouse", "lever", "workday", "ashby", "icims", "smartrecruiters",
    "taleo", "bamboohr", "workable", "jobvite", "oracle", "successfactors",
    "freehire", "indeed",
}

TARGET_INDUSTRY_TERMS = [
    "bank", "insurance", "consulting", "telecom", "technology", "tech",
    "saas", "software", "retail", "government", "crown", "university",
    "hospital", "healthcare", "fintech", "analytics", "ai",
]


def _as_text(value: object) -> str:
    return str(value or "").strip()


def _contains_any(text: str, terms: list[str] | set[str]) -> bool:
    lowered = text.lower()
    return any(term.lower() in lowered for term in terms)


def _size_floor(size: object) -> int:
    text = _as_text(size).lower().replace(",", "")
    if not text:
        return 0
    if "1000" in text or "1001" in text or "5000" in text or "10000" in text:
        return 1000
    numbers = [int(value) for value in re.findall(r"\d+", text)]
    return min(numbers) if numbers else 0


def _job_url_live_enough(url: object) -> bool:
    parsed = urlparse(_as_text(url))
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _infer_ats_type(url: object) -> str:
    text = _as_text(url).lower()
    if "greenhouse.io" in text:
        return "greenhouse"
    if "lever.co" in text:
        return "lever"
    if "myworkdayjobs.com" in text or "workdayjobs.com" in text:
        return "workday"
    if "ashbyhq.com" in text:
        return "ashby"
    if "icims.com" in text:
        return "icims"
    if "smartrecruiters.com" in text:
        return "smartrecruiters"
    return ""


def assess_company_confidence(
    job: pd.Series,
    directory: pd.DataFrame,
) -> pd.Series:
    company = _as_text(job.get("company"))
    title = _as_text(job.get("title"))
    job_url = _as_text(job.get("job_url"))
    ats_source = _as_text(job.get("ats_type") or job.get("site") or job.get("source"))
    profile = match_company_profile(company, job_url, directory)

    profile_name = _as_text(profile.get("company_name", ""))
    profile_domain = normalize_domain(profile.get("company_domain", ""))
    profile_size = _as_text(profile.get("company_size", ""))
    profile_industry = _as_text(profile.get("industry", ""))
    profile_ats_type = _as_text(profile.get("ats_type", "")).lower()
    profile_ats_url = _as_text(profile.get("ats_url", ""))
    profile_locations = _as_text(profile.get("locations", ""))
    priority = int(profile.get("priority", 50) or 50) if profile else 35
    verified = bool(profile.get("verified", False)) if profile else False

    company_text = f"{company} {profile_name} {profile_industry}".lower()
    url_text = job_url.lower()
    score = 35
    reasons: list[str] = []

    if _contains_any(company_text, SUSPICIOUS_COMPANY_TERMS):
        return pd.Series({
            "company_confidence_score": 5,
            "company_confidence_tier": "D",
            "company_confidence_reasons": "suspicious_company_or_agency",
            "pipeline_decision": "reject_company",
            "verified_company_name": profile_name or company,
            "verified_company_domain": profile_domain,
        })

    if not _job_url_live_enough(job_url):
        score -= 20
        reasons.append("missing_or_invalid_job_url-20")

    normalized_company = re.sub(r"[^a-z0-9]+", " ", company.lower()).strip()
    if normalized_company in TIER_A_COMPANIES or profile_name.lower() in TIER_A_COMPANIES:
        score += 45
        reasons.append("tier_a_known_company+45")

    if verified:
        score += 25
        reasons.append("directory_verified+25")

    if priority >= 90:
        score += 15
        reasons.append("high_priority_company+15")
    elif priority >= 70:
        score += 8
        reasons.append("target_company+8")

    if profile_domain:
        score += 10
        reasons.append("company_domain_present+10")
        if profile_domain in url_text:
            score += 8
            reasons.append("job_url_matches_company_domain+8")

    if profile_ats_url:
        score += 8
        reasons.append("ats_url_present+8")
        ats_host = normalize_domain(profile_ats_url)
        if ats_host and ats_host in url_text:
            score += 6
            reasons.append("job_url_matches_ats_host+6")

    ats_type = profile_ats_type or _infer_ats_type(job_url) or ats_source.lower()
    if ats_type in KNOWN_ATS_TYPES:
        score += 8
        reasons.append(f"known_ats:{ats_type}+8")

    size_floor = _size_floor(profile_size)
    if size_floor >= 1000:
        score += 12
        reasons.append("company_size_1000_plus+12")
    elif size_floor >= 501:
        score += 9
        reasons.append("company_size_501_plus+9")
    elif size_floor >= 201:
        score += 5
        reasons.append("company_size_201_plus+5")

    if _contains_any(profile_locations, {"canada", "toronto", "vancouver", "waterloo", "montreal", "ottawa"}):
        score += 8
        reasons.append("canada_presence+8")

    if _contains_any(profile_industry, TARGET_INDUSTRY_TERMS):
        score += 6
        reasons.append("target_industry+6")

    if not profile:
        reasons.append("not_in_target_company_directory")
    if profile and not verified:
        reasons.append("directory_unverified")

    score = max(0, min(100, score))
    if score >= 85:
        tier = "A"
        decision = "enter_pipeline"
    elif score >= 65:
        tier = "B"
        decision = "enter_pipeline"
    elif score >= 35:
        tier = "C"
        decision = "hold_unverified"
    else:
        tier = "D"
        decision = "reject_company"

    return pd.Series({
        "company_confidence_score": score,
        "company_confidence_tier": tier,
        "company_confidence_reasons": ";".join(reasons),
        "pipeline_decision": decision,
        "verified_company_name": profile_name or company,
        "verified_company_domain": profile_domain,
    })


def evaluate_company_confidence(
    jobs: pd.DataFrame,
    directory: pd.DataFrame,
) -> pd.DataFrame:
    if jobs.empty:
        return jobs.copy()

    evaluated = jobs.copy()
    confidence = evaluated.apply(assess_company_confidence, axis=1, directory=directory)
    evaluated = pd.concat([evaluated, confidence], axis=1)
    before = len(evaluated)
    evaluated = evaluated[
        evaluated["company_confidence_score"] >= MIN_COMPANY_CONFIDENCE_SCORE
    ].copy()
    sort_columns = ["company_confidence_score"]
    ascending = [False]
    for column in ["fit_score", "date_posted"]:
        if column in evaluated.columns:
            sort_columns.append(column)
            ascending.append(False)
    evaluated = evaluated.sort_values(
        sort_columns,
        ascending=ascending,
        kind="stable",
    ).reset_index(drop=True)
    print(f"Company confidence kept {len(evaluated)} out of {before} jobs.")
    return evaluated
