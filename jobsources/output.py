"""Write results as CSV, JSON and a Markdown digest with the credits each source requires."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .models import Job

FIELDS = ["posted_at", "title", "company", "location", "salary", "url", "source", "tags", "attribution", "link_ok"]


def write_csv(jobs: list[Job], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for j in jobs:
            w.writerow(j.to_dict())


def write_json(jobs: list[Job], path: Path) -> None:
    path.write_text(json.dumps([j.to_dict() for j in jobs], ensure_ascii=False, indent=2), encoding="utf-8")


def write_markdown(jobs: list[Job], path: Path, title: str = "Remote data jobs") -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# {title} — {today}", "", f"{len(jobs)} roles.", ""]
    for j in jobs:
        when = j.posted_at.strftime("%b %d") if j.posted_at else ""
        extra = " · ".join(x for x in (j.location, j.salary, when) if x)
        lines.append(f"- **[{j.title}]({j.url})** — {j.company}" + (f"  \n  {extra}" if extra else ""))
    credits = sorted({j.attribution for j in jobs if j.attribution})
    if credits:
        lines += ["", "---", "Sources: " + " · ".join(credits) +
                  " · plus employers' own career pages (Greenhouse, Lever, Ashby)."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_all(jobs: list[Job], out_dir: str) -> Path:
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    write_csv(jobs, d / "jobs.csv")
    write_json(jobs, d / "jobs.json")
    write_markdown(jobs, d / "digest.md")
    return d
