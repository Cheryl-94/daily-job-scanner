"""Remotive public API — https://github.com/remotive-com/remote-jobs-api

OFF BY DEFAULT. Terms (checked Dec 2026): max 4 calls/day, jobs delayed 24h,
link back to the Remotive URL AND name Remotive as the source, and "displaying
listings to collect signups" is called a breach; other uses need their paid
private API (hello@remotive.com). A subscription newsletter fits that
description, so get written permission before enabling this.
"""
from __future__ import annotations

from ..http import get_json
from ..models import Job, parse_time

API_URL = "https://remotive.com/api/remote-jobs"
ATTRIBUTION = "Jobs via Remotive (https://remotive.com)"


def fetch(session, cfg: dict) -> list[Job]:
    data = get_json(session, API_URL, category=cfg.get("category", "data"))
    out = []
    for j in data.get("jobs", []):
        out.append(Job(
            source="remotive",
            title=(j.get("title") or "").strip(),
            company=(j.get("company_name") or "").strip(),
            url=j.get("url", ""),
            location=j.get("candidate_required_location") or "Remote",
            remote=True,
            posted_at=parse_time(j.get("publication_date")),
            salary=j.get("salary") or "",
            tags=list(j.get("tags") or [])[:5],
            attribution=ATTRIBUTION,
        ))
    return out
