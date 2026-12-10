"""Fetch from every enabled source, filter, dedupe, check links."""
from __future__ import annotations

import logging

import requests
import yaml

from .dedupe import dedupe
from .filters import RoleFilter
from .http import make_session
from .linkcheck import check_all
from .models import Job
from .sources import ats, himalayas, remoteok, remotive, wwr

log = logging.getLogger(__name__)

SOURCES = {
    "himalayas": himalayas.fetch,
    "remoteok": remoteok.fetch,
    "ats": ats.fetch,
    "remotive": remotive.fetch,  # off by default, see module docstring
    "wwr": wwr.fetch,            # off by default, see module docstring
}


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def fetch_all(config: dict, session=None) -> tuple[list[Job], dict]:
    session = session or make_session()
    jobs, stats = [], {}
    for name, fn in SOURCES.items():
        cfg = (config.get("sources") or {}).get(name) or {}
        if not cfg.get("enabled", False):
            continue
        try:
            got = fn(session, cfg)
            stats[name] = len(got)
            log.info("%s: %d raw jobs", name, len(got))
            jobs.extend(got)
        except (requests.RequestException, ValueError) as e:  # one bad source never kills the run
            stats[name] = f"error: {e}"
            log.warning("%s failed: %s", name, e)
    return jobs, stats


def run(config: dict, session=None, check_links: bool | None = None) -> tuple[list[Job], dict]:
    session = session or make_session()
    raw, stats = fetch_all(config, session)
    f = config.get("filter") or {}
    rf = RoleFilter(f.get("include"), f.get("exclude"), f.get("remote_only", True), f.get("max_age_days", 14))
    kept = rf.apply(raw)
    unique = dedupe(kept, config.get("source_priority"))
    if check_links if check_links is not None else config.get("check_links", True):
        unique = check_all(session, unique)
    unique.sort(key=lambda j: (j.posted_at is None, -(j.posted_at.timestamp() if j.posted_at else 0)))
    stats.update(raw_total=len(raw), after_filter=len(kept), after_dedupe_and_links=len(unique))
    return unique, stats
