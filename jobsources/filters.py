"""Keep remote data / analytics / statistics roles."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .models import Job

DEFAULT_INCLUDE = [
    r"\bdata\b", r"analytic", r"\banalyst\b", r"statistic", r"biostatist", r"econometric",
    r"\bquant(itative)?\b", r"machine learning", r"\bml\b", r"business intelligence", r"\bbi\b",
    r"insights?", r"decision scien", r"research scien", r"actuar", r"\bsql\b",
]
DEFAULT_EXCLUDE = [
    r"data ?cent(er|re)", r"\bsales\b", r"account (executive|manager)", r"\brecruit", r"\bintern\b",
    r"customer success", r"\bsupport\b", r"marketing manager", r"data entry",
]


def _compile(patterns):
    return [re.compile(p, re.I) for p in patterns]


class RoleFilter:
    def __init__(self, include=None, exclude=None, remote_only=True, max_age_days=14):
        self.include = _compile(include or DEFAULT_INCLUDE)
        self.exclude = _compile(exclude or DEFAULT_EXCLUDE)
        self.remote_only = remote_only
        self.max_age = timedelta(days=max_age_days) if max_age_days else None

    def keep(self, job: Job, now: datetime | None = None) -> bool:
        if not job.url or not job.title:
            return False
        if self.remote_only and not job.remote:
            return False
        if not any(p.search(job.title) for p in self.include):
            return False
        if any(p.search(job.title) for p in self.exclude):
            return False
        if self.max_age and job.posted_at:
            now = now or datetime.now(timezone.utc)
            if now - job.posted_at > self.max_age:
                return False
        return True

    def apply(self, jobs):
        return [j for j in jobs if self.keep(j)]
