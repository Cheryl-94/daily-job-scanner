"""Offline tests: a fake HTTP session serves canned responses for each source."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from jobsources.dedupe import dedupe, norm_title
from jobsources.filters import RoleFilter
from jobsources.models import Job, parse_time
from jobsources.pipeline import run
from jobsources.sources import wwr

NOW = datetime.now(timezone.utc)
RECENT_S = int((NOW - timedelta(days=2)).timestamp())
OLD_S = int((NOW - timedelta(days=60)).timestamp())
RECENT_ISO = (NOW - timedelta(days=1)).isoformat()


class Resp:
    def __init__(self, data=None, status=200, url="", text=""):
        self._data, self.status_code, self.url, self.text = data, status, url, text

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            err = requests.HTTPError(f"{self.status_code}")
            err.response = self
            raise err

    def close(self):
        pass


class FakeSession:
    def __init__(self, routes, dead=()):
        self.routes, self.dead, self.calls = routes, set(dead), []

    def get(self, url, params=None, timeout=None, **kw):
        self.calls.append((url, params))
        if url in self.dead:
            return Resp(status=404, url=url)
        for prefix, data in self.routes.items():
            if url.startswith(prefix):
                if callable(data):
                    data = data(params or {})
                return Resp(data, url=url)
        return Resp(status=200, url=url)  # link checks on job pages

    def head(self, url, allow_redirects=True, timeout=None):
        return self.get(url)


HIMALAYAS = {"jobs": [
    {"title": "Senior Data Analyst", "companyName": "Acme Inc.", "applicationLink": "https://himalayas.app/companies/acme/jobs/senior-data-analyst",
     "locationRestrictions": ["Canada"], "pubDate": RECENT_S, "minSalary": 90000, "maxSalary": 120000, "currency": "USD", "categories": ["Data"]},
    {"title": "Account Executive", "companyName": "Acme", "applicationLink": "https://himalayas.app/x/ae", "pubDate": RECENT_S},
    {"title": "Data Scientist", "companyName": "OldCo", "applicationLink": "https://himalayas.app/x/old", "pubDate": OLD_S},
    {"title": "Product Analyst (Remote)", "companyName": "GitLab", "applicationLink": "https://himalayas.app/x/gitlab-pa", "pubDate": RECENT_S},
]}
REMOTEOK = [
    {"legal": "notice"},
    {"position": "Statistician", "company": "BioStat Co", "url": "https://remoteok.com/remote-jobs/123-statistician", "epoch": RECENT_S, "tags": ["stats"]},
    {"position": "Data Center Technician", "company": "Infra", "url": "https://remoteok.com/remote-jobs/124", "epoch": RECENT_S},
    {"position": "Analytics Engineer", "company": "Gone Corp", "url": "https://remoteok.com/remote-jobs/dead", "epoch": RECENT_S},
]
GREENHOUSE = {"jobs": [
    {"title": "Product Analyst", "absolute_url": "https://job-boards.greenhouse.io/gitlab/jobs/1", "location": {"name": "Remote, Americas"}, "first_published": RECENT_ISO},
    {"title": "Data Engineer", "absolute_url": "https://job-boards.greenhouse.io/gitlab/jobs/2", "location": {"name": "San Francisco"}, "first_published": RECENT_ISO},
    {"title": "BI Developer", "absolute_url": "https://job-boards.greenhouse.io/gitlab/jobs/3", "location": {"name": "United States"},
     "metadata": [{"name": "Target Remote Countries", "value": ["United States"]}], "first_published": RECENT_ISO},
]}
ASHBY = {"jobs": [
    {"title": "Data Scientist, Growth", "jobUrl": "https://jobs.ashbyhq.com/ramp/abc", "location": "New York", "isRemote": True, "workplaceType": "Hybrid", "publishedAt": RECENT_ISO, "isListed": True},
    {"title": "Analytics Lead", "jobUrl": "https://jobs.ashbyhq.com/ramp/def", "location": "US", "isRemote": True, "workplaceType": "Remote", "publishedAt": RECENT_ISO, "isListed": True},
]}
LEVER = [
    {"text": "Quantitative Researcher", "hostedUrl": "https://jobs.lever.co/acme/1", "workplaceType": "remote", "categories": {"location": "Toronto"}, "createdAt": RECENT_S * 1000},
]

ROUTES = {
    "https://himalayas.app/jobs/api/search": lambda p: HIMALAYAS if p.get("page") == 1 else {"jobs": []},
    "https://remoteok.com/api": REMOTEOK,
    "https://boards-api.greenhouse.io/v1/boards/gitlab/jobs": GREENHOUSE,
    "https://api.ashbyhq.com/posting-api/job-board/ramp": ASHBY,
    "https://api.lever.co/v0/postings/acme": LEVER,
}

CONFIG = {
    "sources": {
        "himalayas": {"enabled": True, "queries": ["data"], "max_pages": 2},
        "remoteok": {"enabled": True},
        "remotive": {"enabled": False},
        "ats": {"enabled": True, "companies": [
            {"ats": "greenhouse", "token": "gitlab", "name": "GitLab"},
            {"ats": "ashby", "token": "ramp", "name": "Ramp"},
            {"ats": "lever", "token": "acme", "name": "Acme"},
            {"ats": "greenhouse", "token": "doesnotexist"},
        ]},
    },
    "filter": {"max_age_days": 14},
    "check_links": True,
}


def test_end_to_end():
    s = FakeSession(ROUTES, dead={"https://remoteok.com/remote-jobs/dead",
                                  "https://boards-api.greenhouse.io/v1/boards/doesnotexist/jobs"})
    jobs, stats = run(CONFIG, session=s)
    titles = {(j.company, j.title): j for j in jobs}
    assert ("Acme Inc.", "Senior Data Analyst") in titles            # himalayas, recent, data role
    assert ("BioStat Co", "Statistician") in titles                 # remoteok
    assert ("Ramp", "Analytics Lead") in titles                     # ashby remote
    assert ("Acme", "Quantitative Researcher") in titles             # lever remote
    assert ("GitLab", "BI Developer") in titles                     # remote via greenhouse metadata
    assert not any(j.title == "Account Executive" for j in jobs)     # excluded role
    assert not any(j.title == "Data Center Technician" for j in jobs)
    assert not any(j.company == "OldCo" for j in jobs)              # too old
    assert not any(j.title == "Data Engineer" for j in jobs)         # on-site
    assert not any(j.title == "Data Scientist, Growth" for j in jobs)  # hybrid
    assert not any(j.company == "Gone Corp" for j in jobs)          # dead link dropped
    # GitLab Product Analyst on both Himalayas and Greenhouse -> keep the employer's own link
    pa = [j for j in jobs if j.company == "GitLab" and "Product Analyst" in j.title]
    assert len(pa) == 1 and pa[0].url.startswith("https://job-boards.greenhouse.io/")
    # remotive disabled -> never called
    assert not any("remotive" in u for u, _ in s.calls)
    assert stats["after_dedupe_and_links"] == len(jobs)
    # each source keeps its required credit
    assert next(j for j in jobs if j.source == "himalayas").attribution.startswith("Jobs via Himalayas")
    assert next(j for j in jobs if j.source == "remoteok").url.startswith("https://remoteok.com/")


def test_one_source_failing_does_not_kill_run():
    routes = dict(ROUTES)
    routes["https://remoteok.com/api"] = lambda p: (_ for _ in ()).throw(ValueError("bad json"))
    jobs, stats = run(CONFIG, session=FakeSession(routes), check_links=False)
    assert str(stats["remoteok"]).startswith("error")
    assert jobs


def test_norm_title_and_dedupe():
    assert norm_title("Sr. Data Analyst (Remote, US)") == norm_title("Senior Data Analyst")
    a = Job("himalayas", "Data Analyst", "Foo Inc", "https://a")
    b = Job("greenhouse:foo", "Data Analyst - Remote", "Foo", "https://b")
    assert dedupe([a, b]) == [b]


@pytest.mark.parametrize("title,keep", [
    ("Data Analyst", True), ("Biostatistician II", True), ("Senior Analytics Engineer", True),
    ("Business Intelligence Developer", True), ("Data Entry Clerk", False), ("Sales Manager", False),
    ("Frontend Engineer", False), ("Statistical Programmer", True),
])
def test_role_filter(title, keep):
    j = Job("x", title, "Co", "https://x", remote=True, posted_at=NOW)
    assert RoleFilter().keep(j) is keep


def test_parse_time_variants():
    assert parse_time(1700000000).year == 2023
    assert parse_time(1700000000000).year == 2023
    assert parse_time("2026-12-01T10:00:00Z").day == 1
    assert parse_time("Mon, 07 Dec 2026 10:00:00 +0000").day == 7
    assert parse_time("") is None


def test_wwr_parse():
    xml = """<rss><channel><item><title>Acme: Senior Data Scientist</title><link>https://weworkremotely.com/remote-jobs/acme-sds</link>
    <region>Anywhere in the World</region><pubDate>Mon, 07 Dec 2026 10:00:00 +0000</pubDate></item></channel></rss>"""
    [j] = wwr.parse_feed(xml)
    assert (j.company, j.title) == ("Acme", "Senior Data Scientist")
