"""
Claude analysis — prompt building, API/CLI backends, JSON parsing.
"""

import json
import logging
import re

from .config import Config

log = logging.getLogger("funda_scan")

ANALYSIS_PROMPT_TEMPLATE = """You are a house-hunting assistant analyzing Amsterdam apartments for a buyer.

## BUYER'S SEARCH CRITERIA & BENCHMARK
{criteria}

## TASK
Analyze every listing below. For each one:
1. Check all MUST-HAVEs, DEALBREAKERS, FLAGS, and STRONG PREFERENCES from the criteria
2. Compare against the BENCHMARK described in the criteria
3. Classify as "pass" or "eliminated"

Common dealbreakers to watch for:
- Energy label E or lower
- Weak/inactive/unregistered VvE; VvE in oprichting with no reserves
- Low reserve fund with major works planned and no clear funding
- Aggressive erfpacht (canon not yet determined, unfavorable revision terms)
- Verkoop onder voorbehoud van splitsing
- Niet-zelfbewoningsclausule
- Structural issues, major moisture problems
- Very dark apartment with no compensating factors

Rank passing listings: 1=Light quality · 2=Location corridor · 3=Price value · 4=Layout+bedrooms · 5=Clean paperwork · 6=Value vs benchmark €{benchmark_price_per_m2:,}/m²

## OUTPUT FORMAT
Return ONLY valid JSON — no markdown fences, no explanation, just the JSON object.

{{
  "listings": [
    {{
      "listing_id": "12345678",
      "tier": "pass",
      "rank": 1,
      "score": 8,
      "address": "Straatnaam 123",
      "neighbourhood": "Oud-West",
      "price_k": 550,
      "size_m2": 72,
      "bedrooms": 2,
      "energy_label": "A",
      "eigendom": "volle eigendom",
      "light_rating": "☀️☀️☀️",
      "urgency": "🔴",
      "bike_to_yoga_min": 12,
      "flags": ["servicekosten high"],
      "elimination_reason": null,
      "notes": "One sentence: what stands out or why eliminated",
      "vs_benchmark": "better — more light, lower price",
      "benchmark_score": 15
    }}
  ]
}}

Rules:
- listing_id MUST match the ID from the listing header (the number from the URL)
- tier: "pass" for listings that clear all dealbreakers, "eliminated" for those that don't
- rank: integer 1..N for passing listings (1 = best), null for eliminated
- score: 1-10, null for eliminated
- bike_to_yoga_min: approximate bike minutes to the reference location in the criteria
- flags: array of ⚠️ concerns (empty array if none)
- elimination_reason: string if eliminated, null if pass
- vs_benchmark: brief free-text comparison to the benchmark apartment (null if eliminated)
- benchmark_score: integer -100…+100 holistic assessment vs the benchmark apartment
    Weigh: light quality (30%), location (25%), price/m² vs €{benchmark_price_per_m2:,} (20%),
           energy label (10%), eigendom (10%), layout/size (5%).
    +100 = significantly better in all dimensions.
      0  = on par overall.
    -100 = significantly worse.
    null if eliminated.
- EVERY listing in the input must appear in the output exactly once

## LISTINGS ({count} new listings to analyze)

{listings_text}
"""


def build_listings_text(listings_data: list) -> str:
    text = ""
    for listing in listings_data:
        text += f"\n\n=== LISTING ID: {listing['listing_id']} ===\n"
        text += f"URL: {listing['url']}\n"
        text += f"Title: {listing.get('title', 'N/A')}\n"
        text += listing.get("full_text", "No data scraped")
        text += "\n"
    return text


def parse_claude_json(raw: str) -> list:
    """Extract and parse Claude's JSON output."""
    clean = raw.strip()
    if clean.startswith("```"):
        clean = re.sub(r'^```[a-z]*\n?', '', clean)
        clean = re.sub(r'\n?```$', '', clean)
        clean = clean.strip()

    start = clean.find("{")
    end   = clean.rfind("}") + 1
    if start == -1 or end == 0:
        log.error(f"No JSON object found in Claude output: {raw[:200]}")
        return []

    try:
        data = json.loads(clean[start:end])
        return data.get("listings", [])
    except json.JSONDecodeError as e:
        log.error(f"JSON parse error: {e}\nRaw (first 500): {raw[:500]}")
        return []


def _build_prompt(cfg: Config, criteria: str, listings_data: list) -> str:
    return ANALYSIS_PROMPT_TEMPLATE.format(
        criteria=criteria,
        count=len(listings_data),
        listings_text=build_listings_text(listings_data),
        benchmark_price_per_m2=cfg.benchmark.price_per_m2,
    )


def analyze_with_api(cfg: Config, criteria: str, listings_data: list) -> list:
    """Analyze listings via Anthropic API."""
    try:
        import anthropic
    except ImportError:
        log.error("anthropic package not installed. Run: pip install anthropic")
        return []

    if not cfg.anthropic_api_key:
        log.error("ANTHROPIC_API_KEY not set")
        return []

    prompt = _build_prompt(cfg, criteria, listings_data)

    log.info(f"Sending {len(listings_data)} listings to Claude API ({cfg.claude_model})...")
    client = anthropic.Anthropic(api_key=cfg.anthropic_api_key)
    message = client.messages.create(
        model=cfg.claude_model,
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = message.content[0].text
    results = parse_claude_json(raw)
    log.info(f"Claude returned {len(results)} analyzed listings")
    return results


def analyze_with_cli(cfg: Config, criteria: str, listings_data: list) -> list:
    """Analyze via Claude Code CLI in agent mode (file-based)."""
    import subprocess
    import shutil

    claude_bin = shutil.which("claude")
    if not claude_bin:
        log.error("'claude' command not found. Is Claude Code installed and on PATH?")
        return []

    prompt = _build_prompt(cfg, criteria, listings_data)

    prompt_file = cfg.root_dir / "_funda_prompt.txt"
    output_file = cfg.root_dir / "_funda_output.txt"
    output_file.unlink(missing_ok=True)

    prompt_file.write_text(prompt, encoding="utf-8")
    log.debug(f"Wrote {len(prompt):,} chars to {prompt_file.name}")

    agent_task = (
        f"Read the file {prompt_file}. It contains your complete task and all listings data. "
        f"Follow the instructions exactly — return valid JSON as described. "
        f"Write ONLY the JSON object (no markdown, no explanation) to {output_file}. "
        f"Do not ask questions. Just read, analyze, and write the file."
    )

    log.info("Starting Claude Code agent...")
    try:
        result = subprocess.run(
            [claude_bin, "--dangerously-skip-permissions", "-p", agent_task],
            capture_output=True, text=True, timeout=1800, cwd=str(cfg.root_dir),
        )

        raw = ""
        if output_file.exists() and output_file.stat().st_size > 10:
            raw = output_file.read_text(encoding="utf-8")
            output_file.unlink(missing_ok=True)
            log.debug(f"Agent wrote {len(raw):,} chars")
        else:
            log.warning("Agent didn't write output file — checking stdout")
            raw = result.stdout.strip()

        prompt_file.unlink(missing_ok=True)

        if not raw:
            log.error(f"No output from agent. stderr: {result.stderr[:300]}")
            return []

        results = parse_claude_json(raw)
        log.info(f"Agent returned {len(results)} analyzed listings")
        return results

    except subprocess.TimeoutExpired:
        log.error("Claude agent timed out after 30 minutes")
        prompt_file.unlink(missing_ok=True)
        return []
    except Exception as e:
        log.error(f"Claude agent failed: {e}")
        return []


def analyze(cfg: Config, criteria: str, listings_data: list, backend: str) -> list:
    """Dispatch to the right backend."""
    if backend == "cli":
        return analyze_with_cli(cfg, criteria, listings_data)
    return analyze_with_api(cfg, criteria, listings_data)
