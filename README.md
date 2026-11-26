# Daily Job Scanner

A Python pipeline that collects new job postings every day, removes duplicates, checks whether each employer looks legitimate, and ranks every posting with an explainable 0–100 fit score.

I built it to manage my own job search for data analyst roles in Canada: instead of scrolling job boards, I review a short, ranked list each morning.

## How it works

1. **Collect** new postings from JobSpy (Indeed, Google Jobs) and public ATS APIs (Greenhouse, Lever, freehire).
2. **Clean and deduplicate** with pandas: normalize fields, merge sources, drop postings already seen in history.
3. **Verify the company**: assign a credibility tier (A–D); Tier D (staffing agencies, invalid links) is filtered out.
4. **Score and rank** each posting with a rule-based 0–100 fit score that lists its reasons.
5. **Output** a ranked CSV plus a run summary.

**Why rules instead of machine learning?** There was no labeled data at the start, and every score needed to be explainable. Each result lists the exact signals behind it, for example `title:data analyst+16; skill:sql+12; location:toronto+10`.

## Sample output

See [`data/sample_output.csv`](data/sample_output.csv) for a few scored rows (job descriptions and contact details removed).

| title | company | fit_score | fit_level | company_confidence_tier |
| --- | --- | --- | --- | --- |
| Consultant, Automation & Analytics | CIBC | 100 | excellent | A |
| Quality & Risk Analyst | Deloitte | 94 | excellent | A |

## Tech stack

Python 3.12 · pandas · python-jobspy · urllib (ATS APIs) · GitHub Actions (scheduling, caching)

## Run locally

```bash
python -m pip install -r requirements.txt
python job_scanner.py
```

## Job fit scoring

Edit `config.py` to tune the scoring profile. The `FIT_*` settings add points for target titles, skills, industries, company signals, preferred locations, and preferred companies. `FIT_CONCERNS` subtracts points for red flags.

The output CSV files include:

- `fit_score`: 0-100 match score
- `fit_level`: `excellent`, `strong`, `possible`, or `weak`
- `fit_reasons`: matched positive signals
- `fit_concerns`: matched concerns or missing description

## GitHub Actions

`.github/workflows/daily-scan.yml` runs the full pipeline on GitHub-hosted runners. In this public demo it runs on demand (**Actions → Daily Job Scanner → Run workflow**); my own copy runs it on a daily schedule.

- Job history is kept in the GitHub Actions cache, so each run only reports postings it has not seen before.
- The top 20 matches are written to the run summary.
- Raw results are never committed, because they contain full job postings and recruiter contact details.

You can tune result limits with `RESULTS_PER_SEARCH`, `FREEHIRE_RESULTS_PER_SEARCH`, and `ATS_DIRECT_RESULTS_PER_COMPANY` in the workflow env.

## Installable CLI

You can run the scanner as an installable command without editing `config.py`:

```bash
pip install git+https://github.com/Cheryl-94/daily-job-scanner.git

daily-job-scanner \
  --titles "Data Analyst,BI Analyst,Risk Analyst" \
  --location "Canada" \
  --hours-old 72 \
  --jobspy-sites "indeed,glassdoor,zip_recruiter,google" \
  --output jobs.csv
```

The CLI writes two files by default:

```text
jobs.csv      all current scored jobs
jobs_new.csv  jobs not already present in history.csv
```

Useful options:

```bash
daily-job-scanner --help
daily-job-scanner --company-file my_target_companies.csv
daily-job-scanner --min-company-confidence 65
daily-job-scanner --no-direct-ats
daily-job-scanner --no-freehire
```

The existing GitHub Action still uses `python job_scanner.py`, so the CLI does not change the scheduled workflow behavior.

## ATS-first sourcing and company confidence

The scanner now combines JobSpy with ATS-first sources:

- `freehire.me` public API for jobs crawled directly from company ATS pages such as Workday, Greenhouse, Lever, Ashby, and iCIMS.
- Direct Greenhouse and Lever scans for companies listed in `data/canada_target_companies.csv`.
- JobSpy searches the configured sites independently. GitHub Actions defaults to `indeed,google` because Glassdoor and ZipRecruiter often block GitHub-hosted runners with 403/WAF; local CLI users can still opt into them with `--jobspy-sites`. The log prints per-site counts so you can see whether a source returned zero jobs or failed.

Target companies live in `data/canada_target_companies.csv` with these fields:

```text
company_name, company_domain, company_size, industry, ats_type, ats_url, locations, priority, verified
```

Each job receives a company verification layer:

- Tier A: high-confidence known enterprise, bank, public company, consulting firm, government, university, hospital, or mature tech company.
- Tier B: normal verified company with enough corporate presence, ATS signal, company domain, and size/location evidence.
- Tier C: unverified but plausible ATS/company slug; keep in results as `hold_unverified`.
- Tier D: suspicious agency/staffing/invalid signal; filtered out before export.

Output CSV files include `company_confidence_score`, `company_confidence_tier`, `pipeline_decision`, `company_confidence_reasons`, `verified_company_name`, and `verified_company_domain`.

To expand the target list, run:

```bash
python scripts/bootstrap_target_companies.py
```

Review `data/canada_target_companies_candidates.csv`, then copy verified rows into `data/canada_target_companies.csv`.
