"""We Work Remotely RSS — https://weworkremotely.com/remote-job-rss-feed

OFF BY DEFAULT. Their API terms (checked Dec 2026) allow commercial use only
for products that do not "compete with or replace" WWR, say applications must
go through WWR, and forbid storing their data. A remote-jobs newsletter could
be read as competing, so ask them before enabling this.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from ..models import Job, parse_time
from ..http import TIMEOUT

DEFAULT_FEEDS = ["https://weworkremotely.com/categories/remote-data-science-jobs.rss"]
ATTRIBUTION = "Jobs via We Work Remotely (https://weworkremotely.com)"


def parse_feed(xml_text: str) -> list[Job]:
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter("item"):
        raw_title = (item.findtext("title") or "").strip()
        company, _, title = raw_title.partition(": ")
        if not title:
            company, title = "", raw_title
        out.append(Job(
            source="wwr",
            title=title.strip(),
            company=company.strip(),
            url=(item.findtext("link") or "").strip(),
            location=(item.findtext("region") or "Remote").strip(),
            remote=True,
            posted_at=parse_time(item.findtext("pubDate")),
            attribution=ATTRIBUTION,
        ))
    return out


def fetch(session, cfg: dict) -> list[Job]:
    out = []
    for feed in cfg.get("feeds") or DEFAULT_FEEDS:
        r = session.get(feed, timeout=TIMEOUT)
        r.raise_for_status()
        out.extend(parse_feed(r.text))
    return out
