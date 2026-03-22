# Fundator

Automated Amsterdam apartment scanner that scrapes [Funda](https://www.funda.nl), analyzes listings with Claude, and generates daily reports — so you never miss a new listing.

## How it works

1. **Scrapes** all search result pages from Funda using Playwright (headed Chromium)
2. **Deduplicates** against a local SQLite database — only new listings are processed
3. **Fetches** detail pages for each new listing (photos, floorplans, descriptions)
4. **Analyzes** each listing against your personal criteria using Claude (API or CLI)
5. **Generates** an HTML report ranking apartments by fit

```
Funda  ──▶  Playwright  ──▶  SQLite (dedup)  ──▶  Claude (analysis)  ──▶  HTML report
```

## Quick start

```bash
# Install dependencies
pip3 install playwright anthropic
python3 -m playwright install chromium

# Run a scan
python3 funda_daily_scan.py                    # uses Anthropic API (needs ANTHROPIC_API_KEY)
python3 funda_daily_scan.py --backend cli      # uses local Claude Code CLI instead
```

Reports are saved to `reports/funda-scan-YYYY-MM-DD.html`.

## Usage

```
python3 funda_daily_scan.py [options]

Options:
  --backend {api,cli}   Claude backend (default: api)
  --stats               Show database overview, no scraping
  --days N              Widen Funda search window to N days (default: 3)
  --debug               Save screenshots + HTML for debugging
  --headless            Run browser headless (may trigger Cloudflare)
```

## Configuration

| File | Purpose |
|------|---------|
| `house_search_instructions.txt` | Your search criteria — edit anytime, picked up on next run |
| `funda_daily_scan.py` | `FUNDA_SEARCH_URL` — your Funda filter URL |

## Scheduling (macOS)

The included `com.funda.dailyscan.plist` runs the scanner daily at 7:00 and 16:00.

```bash
# Install the schedule
cp com.funda.dailyscan.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.funda.dailyscan.plist

# Verify
launchctl list | grep funda

# Test manually
launchctl start com.funda.dailyscan

# Check logs
tail -f logs/funda_scan.log
```

> **Note:** Update paths in the plist file to match your system before installing.

## Project structure

```
├── funda_daily_scan.py              # Main scanner script
├── house_search_instructions.txt    # Personal search criteria
├── com.funda.dailyscan.plist        # macOS launchd schedule
├── reports/                         # Generated HTML reports
├── logs/                            # Scan logs
└── legacy/                          # Archived earlier versions
```

## Requirements

- Python 3.10+
- [Playwright](https://playwright.dev/python/)
- [Anthropic API key](https://console.anthropic.com/) or [Claude Code CLI](https://claude.ai/claude-code)
