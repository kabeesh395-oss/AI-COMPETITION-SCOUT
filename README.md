# AI Competition Scout

A free-first, approval-gated opportunity scout for student innovation competitions.

## What it does
- Searches configured public RSS feeds and challenge directories.
- Normalizes and deduplicates opportunities.
- Scores relevance for STUDY-MATE, Career Hub, BENXAUTOMATION and Personal AI OS.
- Extracts India/online/student/solo eligibility clues, fees and deadlines when present.
- Exports JSON and Markdown reports with source links and verification status.
- Includes a reusable agent skill at skills/competition-scout/SKILL.md.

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
Initial scaffold committed. Automated tests are included but have not yet been observed passing in GitHub Actions. Source coverage and extraction accuracy still require live validation.
