from __future__ import annotations

import pandas as pd

from config import (
    ALLOWED_LOCATIONS,
    EXCLUDED_LOCATIONS,
    KEEP_UNKNOWN_LOCATIONS,
)


INCLUDE_KEYWORDS = [
    "data analyst",
    "business data analyst",
    "bi analyst",
    "reporting analyst",
    "operations analyst",
    "risk analyst",
    "fraud analyst",
    "financial data analyst",
    "financial analyst",
    "analytics consultant",
    "business intelligence developer",
    "business intelligence analyst",
    "junior analytics engineer",
    "analytics engineer",
    "data quality analyst",
    "decision support analyst",
    "research data analyst",
    "research analyst",
    "applied ai analyst",
    "data scientist",
    "machine learning",
    "ml engineer",
    "statistician",
    "statistical",
    "quantitative analyst",
    "analytics",
]

EXCLUDE_KEYWORDS = [
    "director",
    "vice president",
    "head of",
    "principal",
    "staff",
    "manager",
    "intern",
    "internship",
]


def contains_any_keyword(text: str, keywords: list[str]) -> bool:
    normalized_text = str(text).lower().strip()

    return any(
        keyword.lower() in normalized_text
        for keyword in keywords
    )


def title_matches(title: str) -> bool:
    include_match = contains_any_keyword(
        title,
        INCLUDE_KEYWORDS,
    )

    exclude_match = contains_any_keyword(
        title,
        EXCLUDE_KEYWORDS,
    )

    return include_match and not exclude_match


def location_matches(location: str) -> bool:
    normalized_location = str(location).lower().strip()

    if normalized_location in {"", "nan", "none"}:
        return KEEP_UNKNOWN_LOCATIONS

    if contains_any_keyword(
        normalized_location,
        EXCLUDED_LOCATIONS,
    ):
        return False

    return contains_any_keyword(
        normalized_location,
        ALLOWED_LOCATIONS,
    )


def filter_jobs(jobs: pd.DataFrame) -> pd.DataFrame:
    """
    Filter jobs by relevant title and acceptable location.
    """

    if jobs.empty:
        return jobs.copy()

    filtered_jobs = jobs.copy()

    if "title" not in filtered_jobs.columns:
        print(
            "Warning: title column is missing. "
            "No filtering was applied."
        )
        return filtered_jobs

    filtered_jobs["title"] = (
        filtered_jobs["title"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    if "location" not in filtered_jobs.columns:
        filtered_jobs["location"] = ""

    filtered_jobs["location"] = (
        filtered_jobs["location"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    original_count = len(filtered_jobs)

    title_mask = filtered_jobs["title"].apply(
        title_matches
    )

    title_filtered_jobs = filtered_jobs[
        title_mask
    ].copy()

    print(
        f"Title filter kept {len(title_filtered_jobs)} "
        f"out of {original_count} jobs."
    )

    location_mask = title_filtered_jobs["location"].apply(
        location_matches
    )

    location_filtered_jobs = title_filtered_jobs[
        location_mask
    ].copy()

    print(
        f"Location filter kept {len(location_filtered_jobs)} "
        f"out of {len(title_filtered_jobs)} jobs."
    )

    return location_filtered_jobs