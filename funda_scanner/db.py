"""
SQLite database layer — schema, sync, storage, and stats.
"""

import json
import logging
import re
import sqlite3
from pathlib import Path

from .config import Config

log = logging.getLogger("funda_scan")


def get_db(cfg: Config) -> sqlite3.Connection:
    conn = sqlite3.connect(str(cfg.db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS listings (
            listing_id        TEXT PRIMARY KEY,
            url               TEXT NOT NULL,
            first_seen        TEXT NOT NULL,
            last_seen         TEXT NOT NULL,
            is_active         INTEGER DEFAULT 1,
            gone_since        TEXT,
            -- Scraped detail page
            title             TEXT,
            full_text         TEXT,
            scraped_at        TEXT,
            -- Claude analysis
            analyzed          INTEGER DEFAULT 0,
            analyzed_at       TEXT,
            tier              TEXT,
            rank_in_run       INTEGER,
            score             INTEGER,
            address           TEXT,
            neighbourhood     TEXT,
            price_k           INTEGER,
            size_m2           INTEGER,
            bedrooms          INTEGER,
            energy_label      TEXT,
            eigendom          TEXT,
            light_rating      TEXT,
            urgency           TEXT,
            bike_to_yoga_min  INTEGER,
            flags             TEXT,
            elimination_reason TEXT,
            notes             TEXT,
            vs_benchmark      TEXT,
            -- Benchmark performance fields
            price_per_m2      INTEGER,
            benchmark_price_delta_pct REAL,
            benchmark_score   INTEGER
        )
    """)
    conn.commit()


def get_listing_id(url: str) -> str:
    """Extract Funda listing numeric ID from URL."""
    match = re.search(r'-(\d{6,9})-', url)
    if match:
        return match.group(1)
    parts = [p for p in url.rstrip('/').split('/') if p]
    return parts[-1][:30] if parts else url[:30]


def sync_search_results(conn: sqlite3.Connection, all_urls: list, run_ts: str) -> list:
    """
    Compare scraped URLs against DB.
    Returns list of NEW listing IDs (never seen before).
    """
    current_ids = {}
    for url in all_urls:
        lid = get_listing_id(url)
        current_ids[lid] = url

    new_ids = []

    for lid, url in current_ids.items():
        row = conn.execute(
            "SELECT listing_id FROM listings WHERE listing_id = ?", (lid,)
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE listings SET last_seen = ?, is_active = 1, gone_since = NULL WHERE listing_id = ?",
                (run_ts, lid)
            )
        else:
            conn.execute(
                "INSERT INTO listings (listing_id, url, first_seen, last_seen, is_active) VALUES (?, ?, ?, ?, 1)",
                (lid, url, run_ts, run_ts)
            )
            new_ids.append(lid)

    # Mark listings no longer in search results as inactive
    active_in_db = conn.execute(
        "SELECT listing_id FROM listings WHERE is_active = 1"
    ).fetchall()
    for row in active_in_db:
        if row["listing_id"] not in current_ids:
            conn.execute(
                "UPDATE listings SET is_active = 0, gone_since = ? "
                "WHERE listing_id = ? AND gone_since IS NULL",
                (run_ts, row["listing_id"])
            )

    conn.commit()

    total_active = len(current_ids)
    newly_gone = sum(1 for r in active_in_db if r["listing_id"] not in current_ids)
    log.info(
        f"DB sync: {len(new_ids)} new · "
        f"{total_active - len(new_ids)} already known · "
        f"{newly_gone} no longer in search (possibly sold) · "
        f"{total_active} total active"
    )
    return new_ids


def store_detail(conn: sqlite3.Connection, listing_id: str, detail: dict, run_ts: str):
    conn.execute(
        "UPDATE listings SET title = ?, full_text = ?, scraped_at = ? WHERE listing_id = ?",
        (detail.get("title"), detail.get("full_text"), run_ts, listing_id)
    )
    conn.commit()


def calc_benchmark_fields(price_k, size_m2, benchmark_price_per_m2: int):
    """
    Return (price_per_m2, benchmark_price_delta_pct).
    Positive delta = cheaper per m² than benchmark (better value).
    """
    if price_k and size_m2 and size_m2 > 0:
        ppm2 = round(price_k * 1000 / size_m2)
        delta = round((benchmark_price_per_m2 - ppm2) / benchmark_price_per_m2 * 100, 1)
        return ppm2, delta
    return None, None


def store_analysis(conn: sqlite3.Connection, results: list, run_ts: str,
                   benchmark_price_per_m2: int):
    """Store a list of Claude analysis result dicts into the DB."""
    for r in results:
        lid = r.get("listing_id")
        if not lid:
            log.warning(f"Analysis result missing listing_id: {r}")
            continue

        price_per_m2, bm_price_delta = calc_benchmark_fields(
            r.get("price_k"), r.get("size_m2"), benchmark_price_per_m2
        )

        conn.execute("""
            UPDATE listings SET
                analyzed = 1, analyzed_at = ?, tier = ?, rank_in_run = ?,
                score = ?, address = ?, neighbourhood = ?, price_k = ?,
                size_m2 = ?, bedrooms = ?, energy_label = ?, eigendom = ?,
                light_rating = ?, urgency = ?, bike_to_yoga_min = ?,
                flags = ?, elimination_reason = ?, notes = ?,
                vs_benchmark = ?, price_per_m2 = ?,
                benchmark_price_delta_pct = ?, benchmark_score = ?
            WHERE listing_id = ?
        """, (
            run_ts,
            r.get("tier"), r.get("rank"), r.get("score"),
            r.get("address"), r.get("neighbourhood"),
            r.get("price_k"), r.get("size_m2"), r.get("bedrooms"),
            r.get("energy_label"), r.get("eigendom"),
            r.get("light_rating"), r.get("urgency"), r.get("bike_to_yoga_min"),
            json.dumps(r.get("flags") or []),
            r.get("elimination_reason"), r.get("notes"),
            r.get("vs_benchmark"),
            price_per_m2, bm_price_delta, r.get("benchmark_score"),
            lid,
        ))
    conn.commit()


def print_db_stats(conn: sqlite3.Connection, db_path: Path):
    """Print a summary of the database contents."""
    total    = conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
    active   = conn.execute("SELECT COUNT(*) FROM listings WHERE is_active = 1").fetchone()[0]
    gone     = conn.execute("SELECT COUNT(*) FROM listings WHERE is_active = 0").fetchone()[0]
    analyzed = conn.execute("SELECT COUNT(*) FROM listings WHERE analyzed = 1").fetchone()[0]
    passed   = conn.execute("SELECT COUNT(*) FROM listings WHERE tier = 'pass'").fetchone()[0]
    elim     = conn.execute("SELECT COUNT(*) FROM listings WHERE tier = 'eliminated'").fetchone()[0]
    pending  = conn.execute("SELECT COUNT(*) FROM listings WHERE analyzed = 0").fetchone()[0]
    db_size  = db_path.stat().st_size / 1024 if db_path.exists() else 0

    print(f"""
╔══════════════════════════════════════════╗
║        Funda Listings DB — Stats         ║
╠══════════════════════════════════════════╣
  Total ever seen:    {total:>4}
  Currently active:   {active:>4}  (still in Funda search)
  Gone / sold:        {gone:>4}  (no longer showing up)
  ─────────────────────────────────────────
  Analyzed:           {analyzed:>4}
    → Passed:         {passed:>4}
    → Eliminated:     {elim:>4}
  Pending analysis:   {pending:>4}
  ─────────────────────────────────────────
  DB size:            {db_size:.1f} KB
╚══════════════════════════════════════════╝
""")

    if passed > 0:
        print("Top passing listings (by benchmark score):")
        print(f"  {'BM':>5}  {'€/m²':>6}  {'Δ%':>5}  {'Score':>5}  {'Urg'}  Address")
        print(f"  {'─'*5}  {'─'*6}  {'─'*5}  {'─'*5}  {'─'*3}  {'─'*30}")
        rows = conn.execute("""
            SELECT address, neighbourhood, price_k, size_m2, score, urgency,
                   benchmark_score, price_per_m2, benchmark_price_delta_pct
            FROM listings WHERE tier = 'pass'
            ORDER BY benchmark_score DESC NULLS LAST, score DESC NULLS LAST
            LIMIT 10
        """).fetchall()
        for r in rows:
            bm   = f"{r['benchmark_score']:+d}" if r['benchmark_score'] is not None else "  ?"
            ppm2 = f"€{r['price_per_m2']:,}"    if r['price_per_m2']    is not None else "     ?"
            dlt  = f"{r['benchmark_price_delta_pct']:+.0f}%" if r['benchmark_price_delta_pct'] is not None else "    ?"
            sc   = f"{r['score']}/10"            if r['score']           is not None else "    ?"
            urg  = r['urgency'] or " "
            addr = f"{r['address'] or 'N/A'}, {r['neighbourhood'] or '?'}"
            print(f"  {bm:>5}  {ppm2:>6}  {dlt:>5}  {sc:>5}  {urg}  {addr}")
