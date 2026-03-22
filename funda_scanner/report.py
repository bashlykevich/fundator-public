"""
HTML report generation — cards, tables, styling.
"""

import json
from .config import Config


HTML_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 14px; line-height: 1.5;
  background: #f0f2f5; color: #1a1a1a;
}
.container { max-width: 1080px; margin: 0 auto; padding: 24px 16px; }
h1 { font-size: 22px; font-weight: 700; margin-bottom: 6px; }
h2 { font-size: 16px; font-weight: 600; margin: 28px 0 12px; color: #333; }

/* ── Stats bar ── */
.stats { display: flex; gap: 24px; background: #fff;
  border-radius: 8px; padding: 10px 18px; margin-bottom: 24px;
  box-shadow: 0 1px 3px rgba(0,0,0,.08); font-size: 13px; color: #555; }
.stats strong { color: #111; font-size: 15px; }

/* ── Top-pick cards ── */
.cards { display: flex; flex-direction: column; gap: 12px; }
.card {
  background: #fff; border-radius: 10px;
  padding: 16px 20px; box-shadow: 0 1px 4px rgba(0,0,0,.10);
  border-left: 4px solid #4f8ef7;
}
.card.gold   { border-left-color: #f5a623; }
.card.silver { border-left-color: #9b9b9b; }
.card.bronze { border-left-color: #c47c3b; }
.card-title  { font-size: 16px; font-weight: 700; margin-bottom: 4px; }
.card-title a { color: #1a1a1a; text-decoration: none; }
.card-title a:hover { text-decoration: underline; }
.card-hood   { color: #555; font-size: 13px; margin-bottom: 8px; }
.card-meta   { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.pill {
  display: inline-block; padding: 2px 9px; border-radius: 12px;
  font-size: 12px; font-weight: 600; background: #f0f2f5; color: #333;
}
.pill.price  { background: #e8f4e8; color: #2a6b2a; }
.pill.label  { background: #fef9e7; color: #7d6608; }
.pill.label-A, .pill.label-A\\+ { background: #d4edda; color: #155724; }
.pill.light  { background: #fff8e1; }
.pill.eigen  { background: #e3f2fd; color: #0d47a1; }
.pill.erfpacht-ok { background: #e8f5e9; color: #1b5e20; }
.pill.erfpacht-warn { background: #fff3e0; color: #e65100; }
.card-notes  { font-size: 13px; color: #444; margin: 8px 0 6px; font-style: italic; }
.card-flags  { font-size: 12px; color: #c0392b; margin-bottom: 6px; }
.card-bm     { font-size: 12px; color: #555; margin-bottom: 8px; }
.card-bm strong { color: #2a6b2a; }
.card-bm.neg strong { color: #c0392b; }
.card-footer { display: flex; align-items: center; justify-content: space-between; margin-top: 8px; }
.urgency     { font-size: 13px; font-weight: 600; }
.funda-link  {
  display: inline-block; padding: 5px 14px; background: #4f8ef7; color: #fff;
  border-radius: 6px; text-decoration: none; font-size: 12px; font-weight: 600;
}
.funda-link:hover { background: #2e6ce6; }

/* ── Table ── */
.table-wrap { overflow-x: auto; border-radius: 8px;
              box-shadow: 0 1px 3px rgba(0,0,0,.08); }
table { width: 100%; border-collapse: collapse; background: #fff;
        table-layout: fixed; }
thead th {
  background: #f7f8fa; padding: 8px 10px; text-align: left;
  font-size: 12px; font-weight: 600; color: #555; text-transform: uppercase;
  letter-spacing: .4px; border-bottom: 2px solid #e5e7eb;
  white-space: nowrap; overflow: hidden;
}
tbody td {
  padding: 7px 10px; border-bottom: 1px solid #f0f0f0;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
tbody tr:last-child td { border-bottom: none; }
tbody tr:hover td { background: #f7f9ff; }
td.rank  { text-align: center; font-weight: 700; color: #888; width: 40px; }
td.price { text-align: right; font-variant-numeric: tabular-nums; }
td.num   { text-align: center; }
td.center { text-align: center; }
td.addr a { color: #1a1a1a; text-decoration: none; font-weight: 500; }
td.addr a:hover { text-decoration: underline; color: #4f8ef7; }
.bm-pos { color: #2a6b2a; font-weight: 600; }
.bm-neg { color: #c0392b; font-weight: 600; }
.label-chip {
  display: inline-block; padding: 1px 7px; border-radius: 4px;
  font-size: 11px; font-weight: 700;
}
.lA  { background: #d4edda; color: #155724; }
.lB  { background: #d1ecf1; color: #0c5460; }
.lC  { background: #fff3cd; color: #856404; }
.lD  { background: #ffe5b4; color: #7d4e00; }
.lE  { background: #f8d7da; color: #721c24; }
.urg-red    { color: #e53e3e; font-weight: 700; }
.urg-yellow { color: #c7861a; font-weight: 600; }
.urg-white  { color: #999; }

/* ── Eliminated / Legend (collapsible) ── */
details { margin-top: 24px; }
details summary {
  cursor: pointer; font-size: 15px; font-weight: 600;
  padding: 10px 14px; background: #fff; border-radius: 8px;
  box-shadow: 0 1px 3px rgba(0,0,0,.07); list-style: none;
  user-select: none;
}
details summary::-webkit-details-marker { display: none; }
details summary::before { content: "▶ "; font-size: 10px; color: #999; }
details[open] summary::before { content: "▼ "; }
details .inner { margin-top: 8px; }
.elim-table { width: 100%; border-collapse: collapse; background: #fff;
              border-radius: 8px; overflow: hidden;
              box-shadow: 0 1px 3px rgba(0,0,0,.07); table-layout: fixed; }
.elim-table th { background: #fafafa; padding: 7px 12px;
                  font-size: 12px; text-transform: uppercase; color: #888;
                  border-bottom: 1px solid #eee; text-align: left; }
.elim-table td { padding: 6px 12px; border-bottom: 1px solid #f5f5f5;
                  font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.elim-table tr:last-child td { border-bottom: none; }
.legend-grid { display: grid; grid-template-columns: max-content 1fr;
               gap: 4px 16px; background: #fff; border-radius: 8px;
               padding: 14px 18px; box-shadow: 0 1px 3px rgba(0,0,0,.07);
               font-size: 13px; margin-top: 8px; }
.legend-grid dt { font-weight: 600; white-space: nowrap; }
.legend-grid dd { color: #555; }
"""


# ── Helpers ──────────────────────────────────────────────────────────────────

def _esc(s: str) -> str:
    return (str(s)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


def format_eigendom(val: str) -> str:
    if not val:
        return "?"
    lower = val.lower()
    if "volle eigendom" in lower or "eigen grond" in lower:
        return "volle eigendom"
    if "afgekocht" in lower:
        return "erfpacht afgekocht"
    if "erfpacht" in lower:
        return "erfpacht ⚠️"
    return val


def short_eigendom(val: str) -> str:
    if not val:
        return "?"
    lower = val.lower()
    if "volle eigendom" in lower or "eigen grond" in lower:
        return "eigen grond"
    if "afgekocht" in lower:
        return "erfpacht ✓"
    if "erfpacht" in lower:
        return "erfpacht ⚠️"
    return "?"


def shorten_hood(val: str) -> str:
    if not val:
        return "?"
    s = val.split("(")[0].strip()
    s = s.split(" / ")[0].strip()
    return s if len(s) <= 24 else s[:23] + "…"


def _label_chip(label: str) -> str:
    cls = {"A++": "lA", "A+": "lA", "A": "lA", "B": "lB",
           "C": "lC", "D": "lD", "E": "lE"}.get(label, "")
    return f'<span class="label-chip {cls}">{_esc(label)}</span>'


def _eigendom_pill(val: str) -> str:
    e = format_eigendom(val)
    if "volle eigendom" in e:
        return '<span class="pill eigen">eigen grond</span>'
    if "afgekocht" in e:
        return '<span class="pill erfpacht-ok">erfpacht ✓</span>'
    if "erfpacht" in e:
        return '<span class="pill erfpacht-warn">erfpacht ⚠️</span>'
    return f'<span class="pill">{_esc(e)}</span>'


def _urgency_html(u: str) -> str:
    if u == "🔴": return '<span class="urg-red">🔴 Call today</span>'
    if u == "🟡": return '<span class="urg-yellow">🟡 This week</span>'
    return '<span class="urg-white">⚪ No rush</span>'


def _bm_html(r) -> str:
    bm   = r["benchmark_score"]
    delt = r["benchmark_price_delta_pct"]
    parts = []
    if bm is not None:
        sign = "+" if bm >= 0 else ""
        cls  = "bm-pos" if bm >= 0 else "bm-neg"
        parts.append(f'<span class="{cls}">{sign}{bm}</span>')
    if delt is not None:
        ds  = "+" if delt >= 0 else ""
        cls = "bm-pos" if delt >= 0 else "bm-neg"
        parts.append(f'<span class="{cls}">({ds}{delt:.0f}%)</span>')
    return " ".join(parts) if parts else "?"


# ── Tables ───────────────────────────────────────────────────────────────────

def _render_passing_table(rows: list, show_notes: bool = False, start_rank: int = 1) -> list:
    H = []
    notes_col_w = 160

    H.append('<div class="table-wrap"><table>')

    if show_notes:
        H.append(f"""<colgroup>
  <col style="width:38px">
  <col style="width:170px">
  <col style="width:120px">
  <col style="width:120px">
  <col style="width:50px">
  <col style="width:46px">
  <col style="width:95px">
  <col style="width:58px">
  <col style="width:78px">
  <col style="width:38px">
  <col style="width:{notes_col_w}px">
</colgroup>""")
        H.append("""<thead><tr>
  <th>#</th><th>Address</th><th>Neighbourhood</th>
  <th style="text-align:right">Price · €/m²</th>
  <th style="text-align:center">m²/BR</th>
  <th style="text-align:center">Label</th>
  <th>Eigendom</th>
  <th style="text-align:center">Light</th>
  <th style="text-align:right">vs BM</th>
  <th style="text-align:center">⚡</th>
  <th>Hook / Notes</th>
</tr></thead><tbody>""")
    else:
        H.append("""<colgroup>
  <col style="width:38px">
  <col style="width:190px">
  <col style="width:140px">
  <col style="width:128px">
  <col style="width:55px">
  <col style="width:52px">
  <col style="width:105px">
  <col style="width:68px">
  <col style="width:82px">
  <col style="width:42px">
</colgroup>""")
        H.append("""<thead><tr>
  <th>#</th><th>Address</th><th>Neighbourhood</th>
  <th style="text-align:right">Price · €/m²</th>
  <th style="text-align:center">m²/BR</th>
  <th style="text-align:center">Label</th>
  <th>Eigendom</th>
  <th style="text-align:center">Light</th>
  <th style="text-align:right">vs BM</th>
  <th style="text-align:center">⚡</th>
</tr></thead><tbody>""")

    for i, r in enumerate(rows, start_rank):
        star      = "⭐" if i <= 3 else str(i)
        addr      = r["address"] or "?"
        url       = r["url"] or ""
        hood      = shorten_hood(r["neighbourhood"])
        price     = f"€{r['price_k']}k" if r["price_k"] else "?"
        ppm2      = f"€{r['price_per_m2']:,}" if r["price_per_m2"] else "?"
        m2br      = (f"{r['size_m2']}/{r['bedrooms']}"
                     if r["size_m2"] and r["bedrooms"] else "?")
        label     = r["energy_label"] or "?"
        light     = r["light_rating"] or "?"
        urg       = r["urgency"] or "⚪"
        full_hood = _esc(r["neighbourhood"] or "")
        addr_html = (f'<a href="{_esc(url)}" target="_blank" title="{_esc(addr)}">{_esc(addr)}</a>'
                     if url else _esc(addr))
        notes_html = ""
        if show_notes:
            notes_val = r["notes"] or ""
            notes_html = f'<td title="{_esc(notes_val)}">{_esc(notes_val)}</td>'

        H.append(
            f'<tr>'
            f'<td class="rank">{star}</td>'
            f'<td class="addr" title="{_esc(addr)}">{addr_html}</td>'
            f'<td title="{full_hood}">{_esc(hood)}</td>'
            f'<td class="price">{_esc(price)} · {_esc(ppm2)}</td>'
            f'<td class="num">{_esc(m2br)}</td>'
            f'<td class="center">{_label_chip(label)}</td>'
            f'<td>{_eigendom_pill(r["eigendom"])}</td>'
            f'<td class="center">{_esc(light)}</td>'
            f'<td class="price">{_bm_html(r)}</td>'
            f'<td class="center">{_esc(urg)}</td>'
            + notes_html +
            f'</tr>'
        )

    H.append('</tbody></table></div>')
    return H


# ── Main report builder ─────────────────────────────────────────────────────

def generate_report(conn, new_ids: list, run_ts: str, run_label: str,
                    cfg: Config) -> str:
    """Build the inner HTML body for a scan report."""
    if not new_ids:
        return "<p><em>No new listings found this run.</em></p>"

    placeholders = ",".join("?" * len(new_ids))
    rows = conn.execute(f"""
        SELECT * FROM listings
        WHERE listing_id IN ({placeholders})
        ORDER BY
            CASE WHEN tier = 'pass' THEN 0 ELSE 1 END,
            rank_in_run NULLS LAST,
            score DESC NULLS LAST
    """, new_ids).fetchall()

    passing    = [r for r in rows if r["tier"] == "pass"]
    eliminated = [r for r in rows if r["tier"] == "eliminated"]
    unanalyzed = [r for r in rows if r["tier"] is None]

    tier1 = [r for r in passing if (r["bedrooms"] or 0) >= cfg.tier_split_bedrooms]
    tier2 = [r for r in passing if (r["bedrooms"] or 0) < cfg.tier_split_bedrooms]

    H = []

    # Stats bar
    H.append('<div class="stats">')
    H.append(f'  <div><strong>{len(passing)}</strong> passed'
             f' <span style="font-weight:normal;font-size:12px">'
             f'({len(tier1)} × {cfg.tier_split_bedrooms}BR+ · {len(tier2)} × other)</span></div>')
    H.append(f'  <div><strong>{len(eliminated)}</strong> eliminated</div>')
    if unanalyzed:
        H.append(f'  <div><strong>{len(unanalyzed)}</strong> pending analysis</div>')
    H.append('</div>')

    # Top picks
    medals = ["gold", "silver", "bronze"]
    medal_emoji = ["🥇", "🥈", "🥉"]
    top3 = passing[:3]

    if top3:
        H.append('<h2>🏆 Top Picks</h2>')
        H.append('<div class="cards">')
        for i, r in enumerate(top3, 1):
            addr  = r["address"] or "?"
            hood  = r["neighbourhood"] or "?"
            price = f"€{r['price_k']}k"  if r["price_k"]  else "?"
            ppm2  = f"€{r['price_per_m2']:,}/m²" if r["price_per_m2"] else ""
            m2br  = (f"{r['size_m2']}m² / {r['bedrooms']}BR"
                     if r["size_m2"] and r["bedrooms"] else "?")
            label  = r["energy_label"] or "?"
            light  = r["light_rating"] or ""
            yoga   = f"🚲 ~{r['bike_to_yoga_min']}min" if r["bike_to_yoga_min"] else ""
            notes  = r["notes"] or ""
            bench  = r["vs_benchmark"] or ""
            url    = r["url"] or ""
            flags_raw = r["flags"]
            flag_list = json.loads(flags_raw) if flags_raw else []
            bm    = r["benchmark_score"]
            delt  = r["benchmark_price_delta_pct"]

            bm_parts = []
            if bm is not None:
                s = "+" if bm >= 0 else ""
                bm_parts.append(f"score {s}{bm}")
            if delt is not None:
                ds = "+" if delt >= 0 else ""
                bm_parts.append(f"{ds}{delt:.0f}% cheaper/m²" if delt >= 0 else f"{delt:.0f}% pricier/m²")
            bm_str = " · ".join(bm_parts)
            bm_cls = "" if (bm or 0) >= 0 else " neg"

            H.append(f'<div class="card {medals[i-1]}">')
            H.append(f'  <div class="card-title">{medal_emoji[i-1]} ')
            if url:
                H.append(f'    <a href="{_esc(url)}" target="_blank">{_esc(addr)}</a>')
            else:
                H.append(f'    {_esc(addr)}')
            H.append('  </div>')
            H.append(f'  <div class="card-hood">{_esc(hood)}</div>')
            H.append('  <div class="card-meta">')
            H.append(f'    <span class="pill price">{_esc(price)}'
                     + (f' · {_esc(ppm2)}' if ppm2 else '') + '</span>')
            H.append(f'    <span class="pill">{_esc(m2br)}</span>')
            H.append(f'    {_label_chip(label)}')
            if light:
                H.append(f'    <span class="pill light">{light}</span>')
            H.append(f'    {_eigendom_pill(r["eigendom"])}')
            if yoga:
                H.append(f'    <span class="pill">{_esc(yoga)}</span>')
            H.append('  </div>')
            if notes:
                H.append(f'  <div class="card-notes">{_esc(notes)}</div>')
            if flag_list:
                flags_html = " &nbsp;·&nbsp; ".join(f"⚠️ {_esc(f)}" for f in flag_list)
                H.append(f'  <div class="card-flags">{flags_html}</div>')
            if bm_str or bench:
                H.append(f'  <div class="card-bm{bm_cls}"><strong>vs benchmark:</strong> '
                         + _esc(bm_str) + (" — " + _esc(bench) if bench else "") + "</div>")
            H.append('  <div class="card-footer">')
            H.append(f'    <div class="urgency">{_urgency_html(r["urgency"] or "")}</div>')
            if url:
                H.append(f'    <a class="funda-link" href="{_esc(url)}" target="_blank">→ Open on Funda</a>')
            H.append('  </div>')
            H.append('</div>')
        H.append('</div>')

    # Tier 1 table
    H.append(f'<h2>🛏️ {cfg.tier_split_bedrooms}+ Bedroom Apartments</h2>')
    if tier1:
        H.extend(_render_passing_table(tier1, show_notes=False, start_rank=1))
    else:
        H.append(f'<p><em>No {cfg.tier_split_bedrooms}BR+ listings passed screening this run.</em></p>')

    # Tier 2 table
    H.append('<h2 style="margin-top:32px">💡 Other Passing Listings</h2>')
    H.append('<p style="font-size:13px;color:#888;margin:-8px 0 12px">'
             'These listings passed all dealbreakers but have fewer bedrooms. '
             'Check the <em>Hook&nbsp;/&nbsp;Notes</em> column.</p>')
    if tier2:
        H.extend(_render_passing_table(tier2, show_notes=True, start_rank=1))
    else:
        H.append('<p><em>No other listings worth considering this run.</em></p>')

    # Eliminated
    if eliminated:
        H.append(f'<details><summary>❌ Eliminated ({len(eliminated)})</summary>')
        H.append('<div class="inner"><table class="elim-table"><colgroup>')
        H.append('<col style="width:190px"><col style="width:155px"><col style="width:70px"><col></colgroup>')
        H.append('<thead><tr><th>Address</th><th>Neighbourhood</th><th>Price</th><th>Reason</th></tr></thead><tbody>')
        for r in eliminated:
            addr   = r["address"] or r["listing_id"]
            hood   = shorten_hood(r["neighbourhood"])
            price  = f"€{r['price_k']}k" if r["price_k"] else "?"
            reason = r["elimination_reason"] or "see criteria"
            full_hood = _esc(r["neighbourhood"] or "")
            H.append(
                f'<tr><td title="{_esc(addr)}">{_esc(addr)}</td>'
                f'<td title="{full_hood}">{_esc(hood)}</td>'
                f'<td>{_esc(price)}</td>'
                f'<td title="{_esc(reason)}">{_esc(reason)}</td></tr>'
            )
        H.append('</tbody></table></div></details>')

    if unanalyzed:
        H.append('<p style="margin-top:16px;color:#888"><em>Pending analysis: '
                 + ", ".join(_esc(r["listing_id"]) for r in unanalyzed) + "</em></p>")

    # Legend
    bm_ppm2 = cfg.benchmark.price_per_m2
    H.append('<details><summary>📖 Legend</summary><div class="inner">')
    H.append('<dl class="legend-grid">')
    for term, defn in [
        ("☀️☀️☀️ / ☀️☀️ / ☀️", "Light quality: excellent / good / limited"),
        ("🔴 🟡 ⚪", "Urgency: call today / this week / no rush"),
        ("vs BM score", f"Holistic −100…+100 vs benchmark {cfg.benchmark.name}. Positive = better overall deal."),
        ("(±% price/m²)", f"Price per m² vs benchmark €{bm_ppm2:,}/m². Positive = cheaper per m²."),
        ("m²/BR", "Apartment size in m² / number of bedrooms"),
        ("eigen grond", "Volle eigendom — freehold, no ground lease"),
        ("erfpacht ✓", "Erfpacht afgekocht — ground lease bought out (effectively freehold)"),
        ("erfpacht ⚠️", "Active ground lease — check canon revision terms carefully"),
    ]:
        H.append(f'<dt>{_esc(term)}</dt><dd>{_esc(defn)}</dd>')
    H.append('</dl></div></details>')

    return "\n".join(H)


def build_html_page(run_label: str, subtitle: str, body_html: str) -> str:
    """Wrap the report body in a full HTML page."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_esc(run_label)}</title>
  <style>{HTML_CSS}</style>
</head>
<body>
<div class="container">
  <h1>{_esc(run_label)}</h1>
  <p style="color:#888;font-size:13px;margin-bottom:16px">{_esc(subtitle)}</p>
{body_html}
</div>
</body>
</html>"""
