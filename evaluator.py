from __future__ import annotations

import pandas as pd

from config import (
    FIT_BASE_SCORE,
    FIT_COMPANY_SIGNALS,
    FIT_CONCERNS,
    FIT_INDUSTRIES,
    FIT_PREFERRED_COMPANIES,
    FIT_PREFERRED_LOCATIONS,
    FIT_SKILLS,
    FIT_TARGET_TITLES,
)


def _contains(text: str, term: str) -> bool:
    return term.lower().strip() in str(text).lower()


def _score_level(score: int) -> str:
    if score >= 85:
        return "excellent"
    if score >= 70:
        return "strong"
    if score >= 55:
        return "possible"
    return "weak"


def _apply_weighted_matches(
    text: str,
    weights: dict[str, int],
    prefix: str,
) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []

    for term, weight in weights.items():
        if _contains(text, term):
            score += int(weight)
            reasons.append(f"{prefix}:{term}+{int(weight)}")

    return score, reasons


def evaluate_job_fit(job: pd.Series) -> pd.Series:
    title = str(job.get("title", ""))
    company = str(job.get("company", ""))
    location = str(job.get("location", ""))
    description = str(job.get("description", ""))
    remote_value = str(job.get("is_remote", "")).lower()
    is_remote = remote_value in {"true", "1", "yes", "remote"}

    title_text = title.lower()
    company_text = company.lower()
    location_text = location.lower()
    combined_text = f"{title} {company} {location} {description}".lower()

    score = int(FIT_BASE_SCORE)
    reasons: list[str] = []
    concerns: list[str] = []

    points, matched = _apply_weighted_matches(
        title_text,
        FIT_TARGET_TITLES,
        "title",
    )
    score += points
    reasons.extend(matched)

    for weights, prefix in [
        (FIT_SKILLS, "skill"),
        (FIT_INDUSTRIES, "industry"),
        (FIT_COMPANY_SIGNALS, "company_signal"),
    ]:
        points, matched = _apply_weighted_matches(
            combined_text,
            weights,
            prefix,
        )
        score += points
        reasons.extend(matched)

    for term, weight in FIT_PREFERRED_LOCATIONS.items():
        if _contains(location_text, term) or (term.lower() == "remote" and is_remote):
            score += int(weight)
            reasons.append(f"location:{term}+{int(weight)}")

    for company_name in FIT_PREFERRED_COMPANIES:
        if _contains(company_text, company_name):
            score += 8
            reasons.append(f"preferred_company:{company_name}+8")

    for concern in FIT_CONCERNS:
        if _contains(combined_text, concern):
            score -= 12
            concerns.append(f"concern:{concern}-12")

    if not description.strip():
        score -= 8
        concerns.append("concern:missing_description-8")

    score = max(0, min(100, score))

    return pd.Series(
        {
            "fit_score": score,
            "fit_level": _score_level(score),
            "fit_reasons": ";".join(reasons),
            "fit_concerns": ";".join(concerns),
        }
    )


def evaluate_job_fits(jobs: pd.DataFrame) -> pd.DataFrame:
    if jobs.empty:
        return jobs.copy()

    evaluated_jobs = jobs.copy()
    fit_columns = evaluated_jobs.apply(evaluate_job_fit, axis=1)
    evaluated_jobs = pd.concat([evaluated_jobs, fit_columns], axis=1)

    sort_columns = ["fit_score"]
    ascending = [False]
    if "date_posted" in evaluated_jobs.columns:
        sort_columns.append("date_posted")
        ascending.append(False)

    evaluated_jobs = evaluated_jobs.sort_values(
        sort_columns,
        ascending=ascending,
        kind="stable",
    ).reset_index(drop=True)

    print(f"Evaluated fit for {len(evaluated_jobs)} jobs.")

    return evaluated_jobs
