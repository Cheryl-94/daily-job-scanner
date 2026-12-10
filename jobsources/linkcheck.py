"""Drop jobs whose link is dead (404/410) or redirects to a generic careers page."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

import requests

from .models import Job

log = logging.getLogger(__name__)
DEAD = {404, 410}


def check(session, job: Job) -> Job:
    try:
        r = session.head(job.url, allow_redirects=True, timeout=15)
        if r.status_code in (403, 405) or r.status_code >= 500:  # many sites refuse HEAD
            r = session.get(job.url, allow_redirects=True, timeout=20, stream=True)
            r.close()
        job.link_ok = r.status_code not in DEAD
        # Greenhouse/Lever/Ashby send closed jobs back to the board index (?error=true etc.)
        if job.link_ok and ("error=true" in r.url or r.url.rstrip("/").endswith(("/jobs", "/careers"))):
            job.link_ok = False
    except requests.RequestException as e:
        log.info("link check error for %s: %s", job.url, e)
        job.link_ok = None  # unknown: keep it, but it is marked
    return job


def check_all(session, jobs: list[Job], workers: int = 8) -> list[Job]:
    with ThreadPoolExecutor(max_workers=workers) as ex:
        checked = list(ex.map(lambda j: check(session, j), jobs))
    dead = [j for j in checked if j.link_ok is False]
    for j in dead:
        log.info("dropping dead link: %s", j.url)
    return [j for j in checked if j.link_ok is not False]
