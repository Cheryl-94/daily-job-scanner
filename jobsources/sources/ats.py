"""Employers' own public job-board APIs (Greenhouse, Lever, Ashby).

These endpoints are published by the ATS vendors so companies can show their
openings on their own sites; they need no key. Links go straight to the
employer's posting, so they are first-hand and stay valid while the job is open.
A company token that no longer exists (company switched ATS) is logged and
skipped, never fatal.
"""
from __future__ import annotations

import logging

import requests

from ..http import get_json
from ..models import Job, parse_time

log = logging.getLogger(__name__)

REMOTE_WORDS = ("remote", "anywhere", "worldwide", "distributed", "work from home")


def _looks_remote(*texts: str) -> bool:
    blob = " ".join(t for t in texts if t).lower()
    return any(w in blob for w in REMOTE_WORDS)


# ---------------------------------------------------------------- Greenhouse
def greenhouse(session, token: str, name: str | None = None) -> list[Job]:
    data = get_json(session, f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs")
    out = []
    for j in (data or {}).get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        offices = " ".join(o.get("name", "") for o in j.get("offices", []) or [])
        # some boards (e.g. Elastic) mark remote only in a custom metadata field
        meta_remote = any("remote" in (m.get("name") or "").lower() and m.get("value")
                          for m in j.get("metadata") or [])
        out.append(Job(
            source=f"greenhouse:{token}",
            title=(j.get("title") or "").strip(),
            company=name or j.get("company_name") or token,
            url=j.get("absolute_url", ""),
            location=loc,
            remote=meta_remote or _looks_remote(loc, offices),
            posted_at=parse_time(j.get("first_published") or j.get("updated_at")),
        ))
    return out


# --------------------------------------------------------------------- Lever
def lever(session, token: str, name: str | None = None, eu: bool = False) -> list[Job]:
    host = "api.eu.lever.co" if eu else "api.lever.co"
    data = get_json(session, f"https://{host}/v0/postings/{token}", mode="json")
    out = []
    for j in data or []:
        cats = j.get("categories") or {}
        loc = cats.get("location") or ", ".join(cats.get("allLocations") or [])
        wt = (j.get("workplaceType") or "").lower()
        out.append(Job(
            source=f"lever:{token}",
            title=(j.get("text") or "").strip(),
            company=name or token,
            url=j.get("hostedUrl", ""),
            location=loc,
            remote=wt == "remote" or _looks_remote(loc),
            posted_at=parse_time(j.get("createdAt")),
            tags=[t for t in (cats.get("team"), cats.get("commitment")) if t],
        ))
    return out


# --------------------------------------------------------------------- Ashby
def _ashby_salary(j: dict) -> str:
    comp = j.get("compensation") or {}
    return comp.get("compensationTierSummary") or comp.get("scrapeableCompensationSalarySummary") or ""


def ashby(session, token: str, name: str | None = None) -> list[Job]:
    data = get_json(session, f"https://api.ashbyhq.com/posting-api/job-board/{token}",
                    includeCompensation="true")
    out = []
    for j in (data or {}).get("jobs", []):
        if j.get("isListed") is False:
            continue
        loc = j.get("location") or ""
        wt = (j.get("workplaceType") or "").lower()
        out.append(Job(
            source=f"ashby:{token}",
            title=(j.get("title") or "").strip(),
            company=name or token,
            url=j.get("jobUrl", ""),
            location=loc,
            remote=wt == "remote" or (j.get("isRemote") is True and wt != "hybrid") or _looks_remote(loc),
            posted_at=parse_time(j.get("publishedAt")),
            salary=_ashby_salary(j),
            tags=[t for t in (j.get("department"), j.get("team")) if t],
        ))
    return out


FETCHERS = {"greenhouse": greenhouse, "lever": lever, "lever_eu": lambda s, t, n=None: lever(s, t, n, eu=True),
            "ashby": ashby}


def fetch(session, cfg: dict) -> list[Job]:
    """cfg = {"companies": [{"ats": "greenhouse", "token": "gitlab", "name": "GitLab"}, ...]}"""
    out: list[Job] = []
    for c in cfg.get("companies") or []:
        ats, token = c.get("ats", "").lower(), c.get("token", "")
        fn = FETCHERS.get(ats)
        if not fn or not token:
            log.warning("skipping bad company entry: %s", c)
            continue
        try:
            jobs = fn(session, token, c.get("name"))
            if c.get("all_remote"):  # remote-first company: every role is remote
                for j in jobs:
                    j.remote = True
            log.info("%s:%s -> %d postings", ats, token, len(jobs))
            out.extend(jobs)
        except requests.HTTPError as e:
            log.warning("%s:%s failed (%s); check the token or whether the company changed ATS",
                        ats, token, e.response.status_code if e.response is not None else e)
        except (requests.RequestException, ValueError, AttributeError, TypeError) as e:
            log.warning("%s:%s failed: %s", ats, token, e)
    return out
