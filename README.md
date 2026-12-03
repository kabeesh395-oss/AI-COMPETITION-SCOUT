# AI Competition Scout

A free-first, approval-gated opportunity scout for student innovation competitions.

## What it does
- Searches configured public RSS feeds and challenge directories.
- Normalizes and deduplicates opportunities.
- Scores relevance for STUDY-MATE, Career Hub, BENXAUTOMATION and other AI/software projects.
- Flags India/online/student/solo eligibility signals, fees and deadlines when present.
- Exports JSON and Markdown reports with source links and verification status.

## Safety
This project is a discovery and preparation assistant, not an auto-submitter. It never creates accounts, pays fees, accepts legal terms, uploads personal data, emails organizers, or submits applications. Every opportunity remains **unverified** until its official rules page is checked. A human must approve every consequential action.

## Quick start (Python 3.11+)
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e .
python -m scout
```

Reports are written to `reports/latest.md` and `reports/latest.json`.

## Browser automation
Playwright is an optional open-source browser engine for controlled, local page inspection. Install it with:
```bash
pip install -e ".[browser]"
playwright install chromium
```
Browser Use is deliberately not a required dependency: its current hosted defaults may incur usage charges. The core scout works without an LLM or paid API.

## Configuration
Edit `config/sources.json` to add public RSS feeds or HTML listing pages. Respect each site's terms, robots policy and rate limits. The scanner only reads public pages; it does not bypass logins or CAPTCHAs.

## Daily run
GitHub Actions runs the scanner daily and uploads the report as an artifact. You can also run it manually from the Actions tab.

## Project status
Initial scaffold. Discovery coverage and extraction quality must be validated against real sources before relying on results.
