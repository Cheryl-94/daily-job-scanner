"""Remote OK public API — https://remoteok.com/api

Terms (https://remoteok.com/legal, checked Dec 2026): you must link back to
Remote OK with a hyperlink wherever its data is shown. We therefore use the
Remote OK job page (`url`) as the link, not the employer's apply link.
The first element of the response is a legal notice, not a job.
"""
from __future__ import annotations

from ..http import get_json
from ..models import Job, parse_time

API_URL = "https://remoteok.com/api"
ATTRIBUTION = "Jobs via Remote OK (https://remoteok.com)"


def fetch(session, cfg: dict) -> list[Job]:
    data = get_json(session, API_URL)
    out = []
    for j in data:
        if not isinstance(j, dict) or "position" not in j:
            continue  # skip the legal notice
        url = j.get("url") or (f"https://remoteok.com/remote-jobs/{j['slug']}" if j.get("slug") else "")
        if not url:
            continue
        lo, hi = j.get("salary_min"), j.get("salary_max")
        out.append(Job(
            source="remoteok",
            title=(j.get("position") or "").strip(),
            company=(j.get("company") or "").strip(),
            url=url,
            location=j.get("location") or "Remote",
            remote=True,
            posted_at=parse_time(j.get("epoch") or j.get("date")),
            salary=f"USD {lo}–{hi}" if lo and hi else "",
            tags=list(j.get("tags") or [])[:5],
            attribution=ATTRIBUTION,
        ))
    return out
