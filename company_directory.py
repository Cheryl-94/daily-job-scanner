from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd


COMPANY_DIRECTORY_PATH = Path("data/canada_target_companies.csv")
DIRECTORY_COLUMNS = [
    "company_name",
    "company_domain",
    "company_size",
    "industry",
    "ats_type",
    "ats_url",
    "locations",
    "priority",
    "verified",
]


def normalize_company_name(value: object) -> str:
    text = str(value or "").lower()
    text = re.sub(r"\b(inc|inc\.|ltd|ltd\.|llc|corp|corp\.|corporation|company|co|co\.)\b", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_domain(value: object) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    host = urlparse(text).netloc or urlparse(text).path
    return host.removeprefix("www.").split("/")[0]


def load_company_directory(path: Path = COMPANY_DIRECTORY_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=DIRECTORY_COLUMNS + ["company_key", "domain_key"])

    directory = pd.read_csv(path, dtype=str, keep_default_na=False)
    for column in DIRECTORY_COLUMNS:
        if column not in directory.columns:
            directory[column] = ""

    directory = directory[DIRECTORY_COLUMNS].copy()
    directory["company_key"] = directory["company_name"].map(normalize_company_name)
    directory["domain_key"] = directory["company_domain"].map(normalize_domain)
    directory["priority"] = pd.to_numeric(
        directory["priority"],
        errors="coerce",
    ).fillna(50).astype(int)
    directory["verified"] = directory["verified"].astype(str).str.lower().isin(
        {"1", "true", "yes", "y"}
    )
    return directory


def match_company_profile(
    company_name: object,
    job_url: object,
    directory: pd.DataFrame,
) -> dict[str, object]:
    if directory.empty:
        return {}

    company_key = normalize_company_name(company_name)
    url_text = str(job_url or "").lower()
    url_domain = normalize_domain(url_text)

    exact = directory[directory["company_key"] == company_key]
    if not exact.empty:
        return exact.iloc[0].to_dict()

    for _, row in directory.iterrows():
        row_key = str(row.get("company_key", ""))
        domain_key = str(row.get("domain_key", ""))
        ats_url = str(row.get("ats_url", "")).lower()
        if row_key and (row_key in company_key or company_key in row_key):
            return row.to_dict()
        if domain_key and (domain_key in url_text or domain_key == url_domain):
            return row.to_dict()
        if ats_url and ats_url in url_text:
            return row.to_dict()

    return {}
