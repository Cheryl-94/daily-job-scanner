from __future__ import annotations
from ats_scanner import collect_ats_jobs
from company_directory import load_company_directory
from company_verifier import evaluate_company_confidence
from filters import filter_jobs
from evaluator import evaluate_job_fits

from pathlib import Path

import pandas as pd
from jobspy import scrape_jobs

from config import (
    ENABLE_JOBSPY_SEARCH,
    HOURS_OLD,
    JOBSPY_SITES,
    LOCATION,
    RESULTS_PER_SEARCH,
    SEARCH_TERMS,
)


DATA_DIR = Path("data")
CURRENT_JOBS_PATH = DATA_DIR / "jobs.csv"
HISTORY_PATH = DATA_DIR / "history.csv"
NEW_JOBS_PATH = DATA_DIR / "new_jobs.csv"
RESULT_COLUMNS = [
    "title",
    "company",
    "location",
    "company_confidence_score",
    "company_confidence_tier",
    "pipeline_decision",
    "fit_score",
    "fit_level",
    "company_confidence_reasons",
    "fit_reasons",
    "fit_concerns",
    "verified_company_name",
    "verified_company_domain",
    "ats_type",
    "date_posted",
    "search_term",
    "jobspy_site",
    "job_url",
    "job_key",
    "status_message",
]


def save_empty_results(message: str) -> None:
    """Write fresh empty result files so artifacts never contain stale CSVs."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    empty_results = pd.DataFrame(columns=RESULT_COLUMNS)
    empty_results.loc[0, "status_message"] = message
    empty_results.to_csv(CURRENT_JOBS_PATH, index=False)
    empty_results.to_csv(NEW_JOBS_PATH, index=False)
    print(message)
    print(f"Saved empty current jobs to: {CURRENT_JOBS_PATH}")
    print(f"Saved empty new jobs to: {NEW_JOBS_PATH}")


def search_jobs(search_term: str, site_name: str) -> pd.DataFrame:
    """Search one JobSpy site for one search term."""

    print(f"\nSearching for: {search_term} on {site_name}")

    jobs = scrape_jobs(
        site_name=site_name,
        search_term=search_term,
        location=LOCATION,
        results_wanted=RESULTS_PER_SEARCH,
        hours_old=HOURS_OLD,
        country_indeed="Canada",
    )

    if jobs.empty:
        print(f"Found 0 jobs for: {search_term} on {site_name}")
        return jobs

    jobs["search_term"] = search_term
    jobs["jobspy_site"] = site_name
    print(f"Found {len(jobs)} jobs for: {search_term} on {site_name}")

    return jobs


def collect_jobspy_jobs() -> pd.DataFrame:
    """Collect and combine JobSpy results from all configured search terms and sites."""

    if not ENABLE_JOBSPY_SEARCH:
        return pd.DataFrame()

    results: list[pd.DataFrame] = []

    for search_term in SEARCH_TERMS:
        for site_name in JOBSPY_SITES:
            try:
                jobs = search_jobs(search_term, site_name)

                if jobs.empty:
                    continue

                results.append(jobs)

            except Exception as exc:
                print(f"Search failed for '{search_term}' on {site_name}: {exc}")

    if not results:
        return pd.DataFrame()

    combined_jobs = pd.concat(results, ignore_index=True)
    site_counts = combined_jobs["jobspy_site"].fillna("unknown").value_counts()
    print("\nJobSpy results by site:")
    for site_name, count in site_counts.items():
        print(f"- {site_name}: {count}")

    return combined_jobs


def collect_jobs() -> pd.DataFrame:
    """Collect jobs from JobSpy plus ATS-first sources."""

    frames = [collect_jobspy_jobs(), collect_ats_jobs()]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame()

    combined_jobs = pd.concat(frames, ignore_index=True, sort=False)
    print(f"Collected {len(combined_jobs)} total jobs across all sources.")
    return combined_jobs


def add_job_key(jobs: pd.DataFrame) -> pd.DataFrame:
    """
    Add a stable identifier for each job.

    Prefer the job URL. If no URL is available, use a combination of
    title, company, and location.
    """

    jobs = jobs.copy()

    for column in ["job_url", "title", "company", "location"]:
        if column not in jobs.columns:
            jobs[column] = ""

        jobs[column] = jobs[column].fillna("").astype(str).str.strip()

    fallback_key = (
        jobs["title"].str.lower()
        + "|"
        + jobs["company"].str.lower()
        + "|"
        + jobs["location"].str.lower()
    )

    jobs["job_key"] = jobs["job_url"].where(
        jobs["job_url"] != "",
        fallback_key,
    )

    jobs = jobs.drop_duplicates(subset=["job_key"])

    return jobs


def load_history() -> pd.DataFrame:
    """Load jobs found during previous runs."""

    if not HISTORY_PATH.exists():
        print("No existing history file found.")
        return pd.DataFrame()

    try:
        history = pd.read_csv(HISTORY_PATH)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()

    if "job_key" not in history.columns:
        return pd.DataFrame()

    print(f"Loaded {len(history)} jobs from history.")

    return history


def find_new_jobs(
    current_jobs: pd.DataFrame,
    history: pd.DataFrame,
) -> pd.DataFrame:
    """Return jobs whose identifiers are not already in history."""

    if history.empty:
        return current_jobs.copy()

    seen_keys = set(history["job_key"].dropna().astype(str))

    return current_jobs[
        ~current_jobs["job_key"].isin(seen_keys)
    ].copy()


def update_history(
    current_jobs: pd.DataFrame,
    history: pd.DataFrame,
) -> pd.DataFrame:
    """Combine previous history with the current scan."""

    if history.empty:
        updated_history = current_jobs.copy()
    else:
        updated_history = pd.concat(
            [history, current_jobs],
            ignore_index=True,
        )

    updated_history = updated_history.drop_duplicates(
        subset=["job_key"],
        keep="last",
    )

    return updated_history


def save_results(
    current_jobs: pd.DataFrame,
    new_jobs: pd.DataFrame,
    updated_history: pd.DataFrame,
) -> None:
    """Save current results, new jobs, and complete history."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    current_jobs.to_csv(CURRENT_JOBS_PATH, index=False)
    new_jobs.to_csv(NEW_JOBS_PATH, index=False)
    updated_history.to_csv(HISTORY_PATH, index=False)

    print(f"Saved current jobs to: {CURRENT_JOBS_PATH}")
    print(f"Saved new jobs to: {NEW_JOBS_PATH}")
    print(f"Saved history to: {HISTORY_PATH}")


def display_new_jobs(new_jobs: pd.DataFrame) -> None:
    """Print a readable summary of newly discovered jobs."""

    if new_jobs.empty:
        print("\nNo new jobs found.")
        return

    display_columns = [
        column
        for column in [
            "title",
            "company",
            "location",
            "company_confidence_score",
            "company_confidence_tier",
            "pipeline_decision",
            "fit_score",
            "fit_level",
            "date_posted",
            "search_term",
            "job_url",
        ]
        if column in new_jobs.columns
    ]

    print(f"\nFound {len(new_jobs)} new jobs:\n")
    print(new_jobs[display_columns].to_string(index=False))


def main() -> None:
    current_jobs = collect_jobs()

    if current_jobs.empty:
        save_empty_results("No jobs were collected.")
        return

    current_jobs = filter_jobs(current_jobs)

    if current_jobs.empty:
        save_empty_results("No jobs remained after filtering.")
        return

    current_jobs = evaluate_job_fits(current_jobs)
    current_jobs = add_job_key(current_jobs)
    company_directory = load_company_directory()
    current_jobs = evaluate_company_confidence(current_jobs, company_directory)

    if current_jobs.empty:
        save_empty_results("No jobs remained after company confidence filtering.")
        return
    history = load_history()

    new_jobs = find_new_jobs(current_jobs, history)
    updated_history = update_history(current_jobs, history)

    print(f"\nCurrent unique jobs: {len(current_jobs)}")
    print(f"Previously recorded jobs: {len(history)}")
    print(f"New jobs found: {len(new_jobs)}")
    print(f"Updated history size: {len(updated_history)}")

    display_new_jobs(new_jobs)

    save_results(
        current_jobs=current_jobs,
        new_jobs=new_jobs,
        updated_history=updated_history,
    )


if __name__ == "__main__":
    main()