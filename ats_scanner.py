from __future__ import annotations

import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from collections.abc import Iterable
from typing import Any

import pandas as pd

from company_directory import load_company_directory
from config import (
    ATS_DIRECT_RESULTS_PER_COMPANY,
    ENABLE_DIRECT_ATS_SEARCH,
    ENABLE_FREEHIRE_SEARCH,
    FREEHIRE_POSTED_WITHIN_DAYS,
    FREEHIRE_RESULTS_PER_SEARCH,
    SEARCH_TERMS,
)


FREEHIRE_BASE_URL = "https://freehire.me/api/v1/jobs/search"
USER_AGENT = "daily-job-scanner/1.0"


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def _fetch_json(url: str, timeout: int = 25) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout, context=_ssl_context()) as response:
        return json.load(response)


def _query_string(params: dict[str, object]) -> str:
    return urllib.parse.urlencode({key: value for key, value in params.items() if value not in {None, ""}})


def collect_freehire_jobs() -> pd.DataFrame:
    if not ENABLE_FREEHIRE_SEARCH:
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    for search_term in SEARCH_TERMS:
        params = {
            "q": search_term,
            "regions": "north_america",
            "company_type_exclude": "outstaff,agency",
            "posted_within_days": FREEHIRE_POSTED_WITHIN_DAYS,
            "limit": FREEHIRE_RESULTS_PER_SEARCH,
            "offset": 0,
            "sort": "posted_at",
            "order": "desc",
        }
        url = f"{FREEHIRE_BASE_URL}?{_query_string(params)}"
        try:
            payload = _fetch_json(url)
        except Exception as exc:
            print(f"freehire search failed for '{search_term}': {exc}")
            continue

        jobs = payload.get("data", []) if isinstance(payload, dict) else []
        if not jobs:
            print(f"freehire found no jobs for: {search_term}")
            continue

        normalized = [_normalize_freehire_job(job, search_term) for job in jobs]
        frame = pd.DataFrame(normalized)
        frames.append(frame)
        print(f"freehire found {len(frame)} jobs for: {search_term}")
        time.sleep(0.25)

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _normalize_freehire_job(job: dict[str, Any], search_term: str) -> dict[str, object]:
    skills = job.get("skills") or []
    if isinstance(skills, list):
        skills_text = ", ".join(str(skill) for skill in skills)
    else:
        skills_text = str(skills or "")

    return {
        "id": job.get("public_slug") or job.get("external_id") or job.get("url"),
        "site": "freehire",
        "ats_type": job.get("source") or "freehire",
        "job_url": job.get("url", ""),
        "job_url_direct": job.get("url", ""),
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "date_posted": job.get("posted_at", ""),
        "is_remote": str(job.get("work_mode", "")).lower() == "remote",
        "description": job.get("description", ""),
        "skills": skills_text,
        "search_term": search_term,
    }


def collect_direct_ats_jobs() -> pd.DataFrame:
    if not ENABLE_DIRECT_ATS_SEARCH:
        return pd.DataFrame()

    directory = load_company_directory()
    if directory.empty:
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    for _, company in directory.iterrows():
        ats_type = str(company.get("ats_type", "")).lower().strip()
        ats_url = str(company.get("ats_url", "")).strip()
        if ats_type == "greenhouse":
            rows = _collect_greenhouse_company(company, ats_url)
        elif ats_type == "lever":
            rows = _collect_lever_company(company, ats_url)
        else:
            rows = []

        if rows:
            frames.append(pd.DataFrame(rows))
            print(f"direct ATS found {len(rows)} jobs for: {company.get('company_name')}")
        time.sleep(0.15)

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _board_slug_from_url(ats_url: str) -> str:
    text = ats_url.strip().rstrip("/")
    if not text:
        return ""
    parsed = urllib.parse.urlparse(text if "://" in text else "https://" + text)
    parts = [part for part in parsed.path.split("/") if part]
    return parts[-1] if parts else parsed.netloc.split(".")[0]


def _collect_greenhouse_company(company: pd.Series, ats_url: str) -> list[dict[str, object]]:
    board = _board_slug_from_url(ats_url)
    if not board:
        return []
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
    try:
        payload = _fetch_json(url)
    except Exception as exc:
        print(f"greenhouse scan failed for {company.get('company_name')}: {exc}")
        return []

    jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
    return [
        _normalize_greenhouse_job(job, company)
        for job in jobs[:ATS_DIRECT_RESULTS_PER_COMPANY]
        if _title_matches_search_terms(job.get("title", ""))
    ]


def _normalize_greenhouse_job(job: dict[str, Any], company: pd.Series) -> dict[str, object]:
    offices = job.get("offices") or []
    locations = [office.get("name", "") for office in offices if isinstance(office, dict)]
    location = ", ".join(locations) or str(company.get("locations", ""))
    return {
        "id": job.get("id"),
        "site": "direct_ats",
        "ats_type": "greenhouse",
        "job_url": job.get("absolute_url", ""),
        "job_url_direct": job.get("absolute_url", ""),
        "title": job.get("title", ""),
        "company": company.get("company_name", ""),
        "location": location,
        "date_posted": job.get("updated_at", ""),
        "is_remote": "remote" in location.lower(),
        "description": _strip_html(job.get("content", "")),
        "search_term": "direct_ats",
    }


def _collect_lever_company(company: pd.Series, ats_url: str) -> list[dict[str, object]]:
    board = _board_slug_from_url(ats_url)
    if not board:
        return []
    url = f"https://api.lever.co/v0/postings/{board}?mode=json"
    try:
        jobs = _fetch_json(url)
    except Exception as exc:
        print(f"lever scan failed for {company.get('company_name')}: {exc}")
        return []

    if not isinstance(jobs, list):
        return []
    return [
        _normalize_lever_job(job, company)
        for job in jobs[:ATS_DIRECT_RESULTS_PER_COMPANY]
        if _title_matches_search_terms(job.get("text", ""))
    ]


def _normalize_lever_job(job: dict[str, Any], company: pd.Series) -> dict[str, object]:
    categories = job.get("categories") or {}
    location = categories.get("location") or str(company.get("locations", ""))
    description = " ".join(
        str(section.get("content", ""))
        for section in job.get("lists", [])
        if isinstance(section, dict)
    )
    return {
        "id": job.get("id"),
        "site": "direct_ats",
        "ats_type": "lever",
        "job_url": job.get("hostedUrl", ""),
        "job_url_direct": job.get("applyUrl", job.get("hostedUrl", "")),
        "title": job.get("text", ""),
        "company": company.get("company_name", ""),
        "location": location,
        "date_posted": job.get("createdAt", ""),
        "is_remote": "remote" in str(location).lower(),
        "description": _strip_html(description or job.get("descriptionPlain", "")),
        "search_term": "direct_ats",
    }


def _title_matches_search_terms(title: object) -> bool:
    normalized = str(title or "").lower()
    return any(term.lower() in normalized for term in SEARCH_TERMS)


def _strip_html(value: object) -> str:
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    return re.sub(r"\s+", " ", text).strip()


def collect_ats_jobs() -> pd.DataFrame:
    frames = [collect_freehire_jobs(), collect_direct_ats_jobs()]
    frames = [frame for frame in frames if not frame.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
