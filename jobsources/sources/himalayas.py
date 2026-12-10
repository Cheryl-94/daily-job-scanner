"""Himalayas public jobs API — https://himalayas.app/docs/remote-jobs-api

Terms (checked Dec 2026): commercial use allowed; show a visible credit with a
link to himalayas.app; every Apply link must be the job's `applicationLink`;
do not pass jobs on to other job boards / aggregators / Google Jobs / LinkedIn
(so no JobPosting structured data on a website built from this).
Data refreshes every 24h, so one run a day is enough.
"""
from __future__ import annotations

import time

from ..http import get_json
from ..models import Job, parse_time

SEARCH_URL = "https://himalayas.app/jobs/api/search"
ATTRIBUTION = "Jobs via Himalayas (https://himalayas.app)"


def _salary(j: dict) -> str:
    lo, hi, cur = j.get("minSalary"), j.get("maxSalary"), j.get("currency") or ""
    if not lo and not hi:
        return ""
    per = j.get("salaryPeriod") or ""
    return f"{cur} {lo or '?'}–{hi or '?'} {per}".strip()


def fetch(session, cfg: dict) -> list[Job]:
    queries = cfg.get("queries") or ["data analyst"]
    max_pages = int(cfg.get("max_pages", 3))
    jobs: dict[str, Job] = {}
    for q in queries:
        for page in range(1, max_pages + 1):
            data = get_json(session, SEARCH_URL, q=q, page=page, sort="recent")
            batch = data.get("jobs") or []
            for j in batch:
                link = j.get("applicationLink") or j.get("guid")
                if not link:
                    continue
                locs = j.get("locationRestrictions") or []
                jobs[link] = Job(
                    source="himalayas",
                    title=j.get("title", "").strip(),
                    company=(j.get("companyName") or "").strip(),
                    url=link,
                    location=", ".join(locs) if locs else "Worldwide",
                    remote=True,  # Himalayas only lists remote jobs
                    posted_at=parse_time(j.get("pubDate")),
                    salary=_salary(j),
                    tags=list(j.get("categories") or [])[:5],
                    attribution=ATTRIBUTION,
                )
            if len(batch) < 20:
                break
            time.sleep(1)  # stay well inside the shared public allowance
    return list(jobs.values())
