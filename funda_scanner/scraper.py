"""
Playwright-based Funda scraper — search results and detail pages.
"""

import json
import logging
import re
import time
import random

from .config import Config
from .db import get_listing_id

log = logging.getLogger("funda_scan")


def polite_delay(cfg: Config):
    time.sleep(random.uniform(cfg.min_delay, cfg.max_delay))


def extract_urls_from_jsonld(html_content: str) -> list:
    """Extract listing URLs from Funda's server-rendered JSON-LD ItemList."""
    jsonld_blocks = re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>',
        html_content, re.DOTALL
    )
    for block in jsonld_blocks:
        try:
            data = json.loads(block)
            if "ItemList" in str(data.get("@type", "")):
                items = data.get("itemListElement", [])
                return [item["url"] for item in items if "url" in item]
        except Exception:
            pass
    return []


def scrape_search_results(page, cfg: Config, days_override: int = None,
                          debug_mode: bool = False) -> list:
    """
    Navigate Funda search pages and return all listing URLs.
    Paginates until no new results.
    """
    from datetime import datetime

    search_url = cfg.search_url
    if days_override:
        search_url = re.sub(
            r'publication_date=%22\d+%22',
            f'publication_date=%22{days_override}%22',
            search_url
        )
        log.info(f"Publication date filter: last {days_override} days")

    all_urls = []
    cookies_accepted = False

    for page_num in range(0, 20):
        if page_num == 0:
            url = search_url
        else:
            sep = "&" if "?" in search_url else "?"
            url = f"{search_url}{sep}search_result={page_num + 1}"

        log.debug(f"Loading search page {page_num + 1}: {url[:80]}...")
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        time.sleep(2)

        if not cookies_accepted:
            try:
                for btn_text in ["Akkoord", "Accepteer", "Accept all", "Alles accepteren"]:
                    btn = page.locator(f'button:has-text("{btn_text}")')
                    if btn.count() > 0:
                        btn.first.click()
                        log.info(f"Accepted cookies: {btn_text}")
                        try:
                            page.wait_for_load_state("domcontentloaded", timeout=5000)
                        except Exception:
                            pass
                        time.sleep(1)
                        cookies_accepted = True
                        break
            except Exception:
                pass

        try:
            log.debug(f"Page title: {page.title()}")
        except Exception:
            pass

        if debug_mode:
            debug_dir = cfg.root_dir / "debug"
            debug_dir.mkdir(exist_ok=True)
            ts = datetime.now().strftime("%H%M%S")
            page.screenshot(path=str(debug_dir / f"funda-p{page_num}-{ts}.png"), full_page=False)
            (debug_dir / f"funda-p{page_num}-{ts}.html").write_text(page.content(), encoding="utf-8")

        html_content = page.content()
        page_urls = extract_urls_from_jsonld(html_content)

        if not page_urls:
            log.info(f"No listings on page {page_num + 1} — pagination done")
            break

        new_urls = [u for u in page_urls if u not in all_urls]
        if not new_urls:
            log.debug(f"Page {page_num + 1}: only duplicates — pagination done")
            break

        all_urls.extend(new_urls)
        log.debug(f"Page {page_num + 1}: +{len(new_urls)} (total so far: {len(all_urls)})")

        if len(page_urls) < 10:
            log.debug("Last page (fewer than 10 results)")
            break

        polite_delay(cfg)

    all_urls = [u for u in all_urls if "/koop/amsterdam/" in u]
    log.info(f"Total unique Amsterdam listings found: {len(all_urls)}")
    return all_urls


def scrape_listing_detail(page, url: str, cfg: Config) -> dict:
    """Visit a listing detail page and extract its full text."""
    listing_id = get_listing_id(url)
    log.debug(f"  Fetching detail: {listing_id}")
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
        time.sleep(1)
        polite_delay(cfg)

        detail = page.evaluate("""
        () => {
            const main = document.querySelector('main');
            const src  = main || document.body;
            return { text: src.innerText.substring(0, 3000), title: document.title };
        }
        """)
        return {
            "listing_id": listing_id,
            "url": url,
            "title": detail.get("title", ""),
            "full_text": detail.get("text", ""),
        }
    except Exception as e:
        log.warning(f"  Failed to load {url}: {e}")
        return {"listing_id": listing_id, "url": url, "title": "FAILED", "full_text": f"Error: {e}"}
