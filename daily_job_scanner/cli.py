from __future__ import annotations

import argparse
import shutil
from importlib import resources
from pathlib import Path

import pandas as pd


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _default_jobspy_sites() -> str:
    return "indeed,glassdoor,zip_recruiter,google"


def _default_titles() -> str:
    return (
        "Data Analyst,Business Data Analyst,BI Analyst,Reporting Analyst,"
        "Operations Analyst,Risk Analyst,Fraud Analyst,Financial Data Analyst,"
        "Analytics Consultant,Business Intelligence Developer,Junior Analytics Engineer,"
        "Data Quality Analyst,Decision Support Analyst,Research Data Analyst,Applied AI Analyst"
    )


def _ensure_company_directory(data_dir: Path, company_file: Path | None) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    destination = data_dir / "canada_target_companies.csv"
    if company_file is not None:
        shutil.copyfile(company_file, destination)
        return destination
    if destination.exists():
        return destination

    default_file = resources.files("daily_job_scanner").joinpath(
        "defaults/canada_target_companies.csv"
    )
    with resources.as_file(default_file) as path:
        shutil.copyfile(path, destination)
    return destination


def _configure_modules(args: argparse.Namespace) -> tuple[Path, Path]:
    import ats_scanner
    import company_directory
    import config
    import evaluator
    import filters
    import job_scanner

    titles = _split_csv(args.titles)
    jobspy_sites = _split_csv(args.jobspy_sites)
    output_path = Path(args.output).expanduser().resolve()
    new_output_path = (
        Path(args.new_output).expanduser().resolve()
        if args.new_output
        else output_path.with_name(output_path.stem + "_new" + output_path.suffix)
    )
    data_dir = output_path.parent
    history_path = Path(args.history).expanduser().resolve() if args.history else data_dir / "history.csv"

    _ensure_company_directory(data_dir, Path(args.company_file).expanduser().resolve() if args.company_file else None)

    config.SEARCH_TERMS = titles
    config.LOCATION = args.location
    config.HOURS_OLD = args.hours_old
    config.JOBSPY_SITES = jobspy_sites
    config.RESULTS_PER_SEARCH = args.results_per_search
    config.FREEHIRE_RESULTS_PER_SEARCH = args.freehire_results
    config.FREEHIRE_POSTED_WITHIN_DAYS = max(1, round(args.hours_old / 24))
    config.MIN_COMPANY_CONFIDENCE_SCORE = args.min_company_confidence
    config.ENABLE_JOBSPY_SEARCH = not args.no_jobspy
    config.ENABLE_FREEHIRE_SEARCH = args.freehire and not args.no_freehire
    config.ENABLE_DIRECT_ATS_SEARCH = not args.no_direct_ats

    filters.INCLUDE_KEYWORDS = [title.lower() for title in titles] + [
        "data analyst",
        "business intelligence",
        "analytics",
    ]

    evaluator.FIT_TARGET_TITLES = {title.lower(): 14 for title in titles}

    ats_scanner.SEARCH_TERMS = titles
    ats_scanner.FREEHIRE_RESULTS_PER_SEARCH = args.freehire_results
    ats_scanner.FREEHIRE_POSTED_WITHIN_DAYS = config.FREEHIRE_POSTED_WITHIN_DAYS
    ats_scanner.ENABLE_FREEHIRE_SEARCH = config.ENABLE_FREEHIRE_SEARCH
    ats_scanner.ENABLE_DIRECT_ATS_SEARCH = config.ENABLE_DIRECT_ATS_SEARCH

    job_scanner.SEARCH_TERMS = titles
    job_scanner.LOCATION = args.location
    job_scanner.HOURS_OLD = args.hours_old
    job_scanner.JOBSPY_SITES = jobspy_sites
    job_scanner.RESULTS_PER_SEARCH = args.results_per_search
    job_scanner.ENABLE_JOBSPY_SEARCH = config.ENABLE_JOBSPY_SEARCH
    job_scanner.DATA_DIR = data_dir
    job_scanner.CURRENT_JOBS_PATH = output_path
    job_scanner.NEW_JOBS_PATH = new_output_path
    job_scanner.HISTORY_PATH = history_path

    company_directory.COMPANY_DIRECTORY_PATH = data_dir / "canada_target_companies.csv"

    return output_path, new_output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scan recent jobs and export scored CSV results.",
    )
    parser.add_argument(
        "--titles",
        default=_default_titles(),
        help="Comma-separated job titles/search terms.",
    )
    parser.add_argument("--location", default="Canada", help="Search location.")
    parser.add_argument(
        "--hours-old",
        type=int,
        default=72,
        help="Only collect jobs posted in the last N hours for JobSpy.",
    )
    parser.add_argument(
        "--results-per-search",
        type=int,
        default=50,
        help="JobSpy results requested per title.",
    )
    parser.add_argument(
        "--jobspy-sites",
        default=_default_jobspy_sites(),
        help="Comma-separated JobSpy sites, e.g. indeed,glassdoor,zip_recruiter,google,linkedin.",
    )
    parser.add_argument(
        "--freehire-results",
        type=int,
        default=50,
        help="freehire results requested per title.",
    )
    parser.add_argument(
        "--min-company-confidence",
        type=int,
        default=35,
        help="Minimum company confidence score to keep.",
    )
    parser.add_argument(
        "--output",
        default="jobs.csv",
        help="CSV path for all current scored jobs.",
    )
    parser.add_argument(
        "--new-output",
        default="",
        help="CSV path for newly discovered jobs. Defaults to <output>_new.csv.",
    )
    parser.add_argument(
        "--history",
        default="",
        help="CSV path used for deduplication history. Defaults to history.csv beside output.",
    )
    parser.add_argument(
        "--company-file",
        default="",
        help="Optional target company CSV. Defaults to bundled Canada seed list.",
    )
    parser.add_argument("--no-jobspy", action="store_true", help="Disable JobSpy search.")
    parser.add_argument("--freehire", action="store_true", help="Enable freehire search (off by default: many links don't open).")
    parser.add_argument("--no-freehire", action="store_true", help="Disable freehire search (the default; kept for compatibility).")
    parser.add_argument("--no-direct-ats", action="store_true", help="Disable direct Greenhouse/Lever scans.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    output_path, new_output_path = _configure_modules(args)

    import job_scanner

    job_scanner.main()

    print(f"\nWrote current jobs: {output_path}")
    print(f"Wrote new jobs: {new_output_path}")
    try:
        current = pd.read_csv(output_path)
        print(f"Rows in current jobs CSV: {len(current)}")
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
