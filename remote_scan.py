#!/usr/bin/env python3
"""Remote data jobs scanner using only public, terms-friendly sources.

    python remote_scan.py                    # uses config/remote_sources.yaml, writes to output/
    python remote_scan.py --no-link-check    # faster
    python remote_scan.py --check-companies  # report which ATS tokens in the config work

Separate from job_scanner.py (personal Canada search): this pipeline only uses
sources whose terms allow showing their jobs in a commercial newsletter.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from jobsources.http import make_session
from jobsources.output import write_all, write_csv, write_markdown
from jobsources.pipeline import load_config, run
from jobsources.sources import ats


def check_companies(config: dict) -> int:
    session = make_session()
    bad = 0
    for c in ((config.get("sources") or {}).get("ats") or {}).get("companies") or []:
        try:
            n = len(ats.FETCHERS[c["ats"]](session, c["token"], c.get("name")))
            print(f"OK    {c['ats']:<10} {c['token']:<25} {n} postings")
        except Exception as e:  # noqa: BLE001 - report everything
            bad += 1
            print(f"FAIL  {c.get('ats'):<10} {c.get('token'):<25} {e}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/remote_sources.yaml")
    ap.add_argument("--out", default="output")
    ap.add_argument("--no-link-check", action="store_true")
    ap.add_argument("--history", default="output/history.json",
                    help="URLs seen in earlier runs; new_jobs.csv and new_digest.md hold only unseen jobs")
    ap.add_argument("--check-companies", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    config = load_config(a.config)
    if a.check_companies:
        return check_companies(config)
    jobs, stats = run(config, check_links=False if a.no_link_check else None)
    out = write_all(jobs, a.out)

    hist_path = Path(a.history)
    seen = set(json.loads(hist_path.read_text())) if hist_path.exists() else set()
    new = [j for j in jobs if j.url not in seen]
    write_csv(new, out / "new_jobs.csv")
    write_markdown(new, out / "new_digest.md", title="New remote data jobs")
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    hist_path.write_text(json.dumps(sorted(seen | {j.url for j in jobs})))

    stats["new_since_last_run"] = len(new)
    print(json.dumps(stats, indent=2))
    print(f"wrote {len(jobs)} jobs ({len(new)} new) to {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
