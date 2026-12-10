"""Shared HTTP session: polite user agent, retries, timeouts."""
from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "RemoteDataJobsScanner/1.0 (+https://github.com)"
TIMEOUT = 30


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json, application/xml;q=0.9, */*;q=0.8"})
    retry = Retry(total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET", "HEAD"), respect_retry_after_header=True)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    return s


def get_json(session: requests.Session, url: str, **params):
    r = session.get(url, params=params or None, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()
