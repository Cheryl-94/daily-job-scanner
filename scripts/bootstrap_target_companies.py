from __future__ import annotations

import csv
import json
import ssl
import urllib.parse
import urllib.request
from pathlib import Path


OUTPUT = Path("data/canada_target_companies_candidates.csv")
BASE_URL = "https://freehire.me/api/v1/companies"


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def fetch_companies(limit: int = 100, pages: int = 10) -> list[dict[str, object]]:
    companies: list[dict[str, object]] = []
    for page in range(pages):
        params = urllib.parse.urlencode({"limit": limit, "offset": page * limit})
        request = urllib.request.Request(
            f"{BASE_URL}?{params}",
            headers={"User-Agent": "daily-job-scanner/1.0"},
        )
        with urllib.request.urlopen(request, timeout=30, context=_ssl_context()) as response:
            payload = json.load(response)
        companies.extend(payload.get("data", []))
    return companies


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for company in fetch_companies():
        hq_country = str(company.get("hq_country") or "")
        collections = ";".join(company.get("collections") or [])
        industries = ";".join(company.get("industries") or [])
        # This is a candidate generator, not the verified list: review rows before
        # moving them into data/canada_target_companies.csv.
        if hq_country.upper() == "CA" or "fortune500" in collections or "bigtech" in collections:
            rows.append({
                "company_name": company.get("name", ""),
                "company_domain": "",
                "company_size": "",
                "industry": industries,
                "ats_type": "freehire",
                "ats_url": f"https://freehire.me/companies/{company.get('slug', '')}",
                "locations": "Canada" if hq_country.upper() == "CA" else "North America",
                "priority": "60",
                "verified": "false",
                "freehire_slug": company.get("slug", ""),
                "freehire_job_count": company.get("job_count", ""),
                "freehire_collections": collections,
            })

    fieldnames = [
        "company_name", "company_domain", "company_size", "industry",
        "ats_type", "ats_url", "locations", "priority", "verified",
        "freehire_slug", "freehire_job_count", "freehire_collections",
    ]
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} candidate companies to {OUTPUT}")


if __name__ == "__main__":
    main()
