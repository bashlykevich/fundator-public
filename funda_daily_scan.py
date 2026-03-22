#!/usr/bin/env python3
"""
Funda Daily Scanner — thin wrapper around funda_scanner package.

Usage:
  python3 funda_daily_scan.py                    # normal run (API backend)
  python3 funda_daily_scan.py --backend cli      # use Claude Code CLI
  python3 funda_daily_scan.py --stats            # DB overview, no scraping
  python3 funda_daily_scan.py --days 7           # widen search window
  python3 funda_daily_scan.py --debug            # save screenshots + HTML
  python3 funda_daily_scan.py --headless         # invisible browser
  python3 funda_daily_scan.py --analyze-pending  # retry failed analysis
  python3 funda_daily_scan.py --config my.yaml   # use custom config file
"""

from funda_scanner.cli import main

if __name__ == "__main__":
    main()
