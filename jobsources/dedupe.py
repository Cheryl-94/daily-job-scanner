"""Merge the same job seen on several sources.

When duplicates exist we keep the one from the highest-priority source
(employer's own ATS first, because its link is first-hand).
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .models import Job

DEFAULT_PRIORITY = ["greenhouse", "lever", "ashby", "himalayas", "remoteok", "remotive", "wwr"]

_SUFFIX = re.compile(r"\b(inc|llc|ltd|corp|corporation|co|gmbh|plc|technologies|labs)\b\.?", re.I)
_NONWORD = re.compile(r"[^a-z0-9]+")


def norm_company(s: str) -> str:
    return _NONWORD.sub(" ", _SUFFIX.sub("", s.lower())).strip()


def norm_title(s: str) -> str:
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s.lower())          # drop "(Remote)", "[US]" ...
    s = re.sub(r"\b(remote|us|usa|canada|emea|apac|latam|worldwide)\b", " ", s)
    s = s.replace("sr.", "senior").replace("sr ", "senior ").replace("jr.", "junior")
    return _NONWORD.sub(" ", s).strip()


def norm_url(u: str) -> str:
    p = urlsplit(u.strip())
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", ""))


def dedupe(jobs: list[Job], priority: list[str] | None = None) -> list[Job]:
    order = {name: i for i, name in enumerate(priority or DEFAULT_PRIORITY)}
    rank = lambda j: order.get(j.source.split(":")[0], len(order))
    best: dict[tuple, Job] = {}
    seen_urls: dict[str, tuple] = {}
    for j in sorted(jobs, key=rank):
        key = (norm_company(j.company), norm_title(j.title))
        u = norm_url(j.url)
        if key in best or u in seen_urls:
            continue
        best[key] = j
        seen_urls[u] = key
    return list(best.values())
