"""
CLI entry point — argparse + main orchestration.
"""

import argparse
import logging
from datetime import datetime
from pathlib import Path

from .config import load_config
from .db import (
    get_db, init_db, sync_search_results, store_detail,
    store_analysis, print_db_stats, get_listing_id,
)
from .analyzer import analyze
from .report import generate_report, build_html_page, shorten_hood

log = logging.getLogger("funda_scan")


def setup_logging(logs_dir: Path):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(logs_dir / "funda_scan.log", encoding="utf-8"),
        ],
    )


def print_run_summary(conn, new_ids: list, report_path: Path,
                      run_label: str, backend: str):
    """Print a clean, human-readable run summary."""
    passed_rows = conn.execute("""
        SELECT address, neighbourhood, benchmark_score, price_k, bedrooms, urgency
        FROM listings
        WHERE listing_id IN ({})
          AND tier = 'pass'
        ORDER BY benchmark_score DESC NULLS LAST, score DESC NULLS LAST
        LIMIT 5
    """.format(",".join("?" * len(new_ids))), new_ids).fetchall() if new_ids else []

    elim_count = conn.execute(
        "SELECT COUNT(*) FROM listings WHERE listing_id IN ({}) AND tier='eliminated'".format(
            ",".join("?" * len(new_ids))), new_ids
    ).fetchone()[0] if new_ids else 0

    total_pass_ever = conn.execute("SELECT COUNT(*) FROM listings WHERE tier='pass'").fetchone()[0]

    GREEN  = "\033[32m"
    YELLOW = "\033[33m"
    CYAN   = "\033[36m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    RESET  = "\033[0m"

    print(f"\n{BOLD}{'─' * 58}{RESET}")
    print(f"{BOLD}  {run_label}{RESET}")
    print(f"{'─' * 58}")
    print(f"  {GREEN}{BOLD}{len(passed_rows)}{RESET} passed  {DIM}·{RESET}  "
          f"{elim_count} eliminated  {DIM}·{RESET}  "
          f"{DIM}{total_pass_ever} passed all-time  ·  backend: {backend}{RESET}")

    if passed_rows:
        print(f"\n  {CYAN}Top picks:{RESET}")
        for i, r in enumerate(passed_rows, 1):
            bm    = f"{r['benchmark_score']:+d}" if r["benchmark_score"] is not None else " ?"
            price = f"€{r['price_k']}k" if r["price_k"] else "?"
            br    = f"{r['bedrooms']}BR" if r["bedrooms"] else "?"
            urg   = r["urgency"] or "⚪"
            addr  = r["address"] or "?"
            hood  = shorten_hood(r["neighbourhood"]) if r["neighbourhood"] else "?"
            medal = ["🥇", "🥈", "🥉", "  4.", "  5."][i - 1]
            bm_col = GREEN if (r["benchmark_score"] or 0) >= 0 else YELLOW
            print(f"  {medal} {BOLD}{addr}{RESET}  {DIM}{hood}{RESET}  "
                  f"{price} {br}  {bm_col}bm {bm}{RESET}  {urg}")

    print(f"\n  {DIM}Report → {report_path}{RESET}")
    print(f"{'─' * 58}\n")


def main(config_path: str = None):
    cfg = load_config(Path(config_path) if config_path else None)
    setup_logging(cfg.logs_dir)

    parser = argparse.ArgumentParser(description="Funda Scanner (modular)")
    parser.add_argument("--debug",    action="store_true", help="Save screenshots + HTML")
    parser.add_argument("--headless", action="store_true", help="Invisible browser (may trigger Cloudflare)")
    parser.add_argument("--backend",  choices=["api", "cli"], default="api",
                        help="'api' = Anthropic API (default) | 'cli' = Claude Code CLI")
    parser.add_argument("--days",     type=int, default=None,
                        help="Override publication_date filter (default: 3 days)")
    parser.add_argument("--stats",    action="store_true",
                        help="Show DB statistics, then exit")
    parser.add_argument("--analyze-pending", action="store_true",
                        help="Analyze scraped-but-unanalyzed listings (skip scraping)")
    parser.add_argument("--config",   type=str, default=None,
                        help="Path to config.yaml (default: config.yaml in project root)")
    args = parser.parse_args()

    # Re-load config if --config was passed
    if args.config:
        cfg = load_config(Path(args.config))

    conn = get_db(cfg)
    init_db(conn)

    if args.stats:
        print_db_stats(conn, cfg.db_path)
        conn.close()
        return

    run_ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    today  = run_ts[:10]
    hour   = datetime.now().strftime("%Hh")
    log.info(f"=== Funda Scanner — {run_ts} ===")

    criteria_text = ""
    if cfg.criteria_file.exists():
        criteria_text = cfg.criteria_file.read_text(encoding="utf-8")
    else:
        log.error(f"Criteria file not found: {cfg.criteria_file}")
        conn.close()
        return

    # --- Analyze-pending mode ---
    if args.analyze_pending:
        pending = conn.execute("""
            SELECT listing_id, url, title, full_text
            FROM listings
            WHERE full_text IS NOT NULL AND full_text != '' AND analyzed = 0
            ORDER BY first_seen DESC
        """).fetchall()

        if not pending:
            log.info("No pending listings to analyze.")
            print_db_stats(conn, cfg.db_path)
            conn.close()
            return

        log.info(f"--analyze-pending: {len(pending)} listings")
        pending_details = [
            {"listing_id": r["listing_id"], "url": r["url"],
             "title": r["title"] or "", "full_text": r["full_text"] or ""}
            for r in pending
        ]
        pending_ids = [r["listing_id"] for r in pending]

        results = analyze(cfg, criteria_text, pending_details, args.backend)

        if results:
            store_analysis(conn, results, run_ts, cfg.benchmark.price_per_m2)
            passed_count = sum(1 for r in results if r.get("tier") == "pass")
            elim_count   = sum(1 for r in results if r.get("tier") == "eliminated")
            log.info(f"Analysis complete: {passed_count} passed, {elim_count} eliminated")
        else:
            log.error("Claude returned no results")
            conn.close()
            return

        run_label       = f"Funda Pending Analysis — {today} {hour}"
        report_filename = f"funda-pending-{today}-{hour}.html"
        report_body     = generate_report(conn, pending_ids, run_ts, run_label, cfg)
        total_pass      = conn.execute("SELECT COUNT(*) FROM listings WHERE tier='pass'").fetchone()[0]
        subtitle        = f"{len(pending_ids)} analyzed · {total_pass} passed all-time · backend: {args.backend}"

        report = build_html_page(run_label, subtitle, report_body)
        report_path = cfg.reports_dir / report_filename
        report_path.write_text(report, encoding="utf-8")
        log.info(f"Report saved: {report_path}")
        print_run_summary(conn, pending_ids, report_path, run_label, args.backend)
        print_db_stats(conn, cfg.db_path)
        conn.close()
        return

    # --- Browser scraping ---
    from .scraper import scrape_search_results, scrape_listing_detail

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        log.error("playwright not installed. Run: pip install playwright && playwright install chromium")
        conn.close()
        return

    headless = args.headless
    stealth_available = False
    if headless:
        try:
            from playwright_stealth import stealth_sync  # noqa
            stealth_available = True
        except ImportError:
            log.warning("Running headless without stealth — Cloudflare may block.")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1440, "height": 900},
            locale="nl-NL",
        )
        page = context.new_page()
        if headless and stealth_available:
            from playwright_stealth import stealth_sync
            stealth_sync(page)

        # Step 1: Scrape search results
        log.info("Step 1: Scraping search result pages...")
        all_urls = scrape_search_results(page, cfg, days_override=args.days,
                                         debug_mode=args.debug)

        if not all_urls:
            log.info("No listings returned by Funda search.")
            conn.close()
            browser.close()
            return

        # Step 2: Sync with DB
        log.info("Step 2: Syncing with database...")
        new_ids = sync_search_results(conn, all_urls, run_ts)

        if not new_ids:
            log.info("No new listings since last run.")
            report_filename = f"funda-scan-{today}-{hour}.html"
            subtitle = f"Scraped: {len(all_urls)} active · New: 0 · Backend: {args.backend}"
            report = build_html_page(
                f"Funda Scan — {today} {hour}", subtitle,
                "<p><em>No new listings since last scan.</em></p>"
            )
            (cfg.reports_dir / report_filename).write_text(report, encoding="utf-8")
            log.info(f"Report saved: reports/{report_filename}")
            print_db_stats(conn, cfg.db_path)
            conn.close()
            browser.close()
            return

        log.info(f"Step 2 complete: {len(new_ids)} new listings to fetch")

        # Step 3: Fetch detail pages
        log.info(f"Step 3: Fetching detail pages for {len(new_ids)} new listings...")
        url_map = {get_listing_id(u): u for u in all_urls}
        new_details = []
        for idx, lid in enumerate(new_ids, 1):
            url = url_map.get(lid)
            if not url:
                log.warning(f"  No URL for listing_id {lid} — skipping")
                continue
            log.info(f"  Fetching {idx}/{len(new_ids)}: {lid}")
            detail = scrape_listing_detail(page, url, cfg)
            store_detail(conn, lid, detail, run_ts)
            new_details.append(detail)

        browser.close()

    # Step 4: Analyze
    log.info(f"Step 4: Analyzing {len(new_details)} listings ({args.backend})...")
    results = analyze(cfg, criteria_text, new_details, args.backend)

    if results:
        store_analysis(conn, results, run_ts, cfg.benchmark.price_per_m2)
        passed_count = sum(1 for r in results if r.get("tier") == "pass")
        elim_count   = sum(1 for r in results if r.get("tier") == "eliminated")
        log.info(f"Analysis complete: {passed_count} passed, {elim_count} eliminated")
    else:
        log.error("Claude returned no results")

    # Step 5: Report
    log.info("Step 5: Generating report...")

    if args.days and args.days > 3:
        run_label       = f"Funda Catchup Scan — last {args.days} days ({today})"
        report_filename = f"funda-catchup-{args.days}d-{today}.html"
    else:
        run_label       = f"Funda Daily Scan — {today} {hour}"
        report_filename = f"funda-scan-{today}-{hour}.html"

    report_body = generate_report(conn, new_ids, run_ts, run_label, cfg)

    all_active = conn.execute("SELECT COUNT(*) FROM listings WHERE is_active=1").fetchone()[0]
    total_pass = conn.execute("SELECT COUNT(*) FROM listings WHERE tier='pass'").fetchone()[0]
    subtitle   = (f"{len(new_ids)} new · {len(all_urls)} active on Funda · "
                  f"{all_active} in DB · {total_pass} passed all-time · backend: {args.backend}")

    report = build_html_page(run_label, subtitle, report_body)

    report_path = cfg.reports_dir / report_filename
    report_path.write_text(report, encoding="utf-8")
    log.info(f"Report saved: {report_path}")
    print_run_summary(conn, new_ids, report_path, run_label, args.backend)
    print_db_stats(conn, cfg.db_path)
    conn.close()


if __name__ == "__main__":
    main()
