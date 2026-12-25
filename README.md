# AI Competition Scout

<p align="center">
  <img src="assets/ai-competition-scout-logo.svg" alt="AI Competition Scout logo" width="720">
</p>

A free-first, approval-gated opportunity scout for student innovation competitions.

## Use in ordinary ChatGPT

See [docs/CHATGPT-QUICK-START.md](docs/CHATGPT-QUICK-START.md) for copy-paste instructions that work in a standard ChatGPT conversation.

## What it does
- Discovers open and upcoming competitions directly from public official APIs and challenge platforms (Devpost, Unstop, Devfolio, Zindi, DrivenData, AIcrowd) plus Google News RSS leads.
- Normalizes and deduplicates opportunities across canonical URLs and titles.
- Evaluates official rules, deadlines with timezones, fees, solo/team requirements, India/international eligibility, deliverables, and IP/publicity clauses for an 18-year-old B.Tech AI/ML student in India.
- Classifies every lead into: `Verified opportunity`, `Needs eligibility confirmation`, `Not eligible`, `Deadline passed`, or `Suspicious/unverified`.
- Grounds project recommendations (`STUDY-MATE`, `Career Hub`, `BENXAUTOMATION`, `Personal AI OS`) strictly in verified repository capabilities and generates 10-part application packs (registration link, eligibility, deadline, fee, project match & reasoning, required improvements, draft description, draft answers, pitch outline, submission checklist).
- Exports `reports/latest.json` and `reports/latest.md`.
- Includes a reusable agent skill at `skills/competition-scout/SKILL.md`.

## Quick start (Python 3.11+)
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[test]"
pytest -q
python -m scout
```

Reports are written to reports/latest.md and reports/latest.json.

## Browser inspection (optional)
Playwright is an open-source, local browser engine. Install Chromium:
```bash
pip install -e ".[browser]"
playwright install chromium
```
Then call scout.browser_inspect.inspect_page(url) from Python to read a public official rules page. This helper is read-only: it does not click submit, log in, upload files or accept terms.

Browser Use is not a required dependency because its current hosted browser/model defaults can incur usage charges. The core scout works without an LLM or paid API.

## Configuration
Edit config/sources.json to add public RSS feeds or HTML listing pages. Current starter feeds are broad Google News RSS discovery queries, not official proof. Every result is a lead and must be checked against the organizer's canonical rules page. Respect site terms, robots policy and rate limits; do not bypass logins or CAPTCHAs.

## Daily run
GitHub Actions is configured for 08:00 India Standard Time daily and manual dispatch. It runs tests and uploads a 30-day report artifact.

## Approval boundary
The scout may discover, verify and draft. It must not create accounts, submit applications, upload personal data, pay fees, accept legal/publicity terms or contact organizers without fresh explicit approval for that exact action.

## Status
Tested locally on Python 3.11.9 with automated unit tests and live competition scans generating `reports/latest.md` and `reports/latest.json`. GitHub Actions workflow `.github/workflows/daily-scout.yml` validates tests, live scan execution, and report artifacts without paid APIs.

## Verification evidence

A tentative free-entry signal, unparseable deadline or assumed UTC offset keeps an opportunity in the confirmation queue. When a live scan changes a tracked deadline, its timestamp appears alongside the countdown. Tracker rows identify whether the deadline came from the live scan or the tracked entry. Recheck the official rules and get approval before applying.
