"""Common job record shared by every source."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional


@dataclass
class Job:
    source: str               # e.g. "himalayas", "greenhouse:gitlab"
    title: str
    company: str
    url: str                  # the link readers should click (follows each source's terms)
    location: str = ""
    remote: bool = False
    posted_at: Optional[datetime] = None
    salary: str = ""
    tags: list[str] = field(default_factory=list)
    attribution: str = ""     # credit line required by the source, if any
    link_ok: Optional[bool] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["posted_at"] = self.posted_at.isoformat() if self.posted_at else ""
        d["tags"] = ", ".join(self.tags)
        return d


def parse_time(value) -> Optional[datetime]:
    """Accept ISO strings, unix seconds or unix milliseconds."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            v = float(value)
            if v > 1e12:  # milliseconds
                v /= 1000
            return datetime.fromtimestamp(v, tz=timezone.utc)
        s = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, OSError, OverflowError):
        pass
    try:
        from email.utils import parsedate_to_datetime  # RSS dates
        return parsedate_to_datetime(str(value))
    except (TypeError, ValueError):
        return None
