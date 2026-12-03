"""HTML template: the page the headless browser will print."""

from __future__ import annotations

import html
from datetime import date, datetime


def money(value: float) -> str:
    return f"${value:,.2f}"


def pretty_day(value: str) -> str:
    try:
        return date.fromisoformat(value).strftime("%a %d %b")
    except ValueError:
        return value


def _top_product(data: dict) -> str:
    return data["top_products"][0]["product"] if data["top_products"] else "—"


def render_html(data: dict) -> str:
    generated = datetime.fromisoformat(data["generated_at"])
    max_day_revenue = max((row["revenue"] for row in data["per_day"]), default=0) or 1

    top_rows = "\n".join(
        f"""
        <tr>
          <td class="rank">{index}</td>
          <td>{html.escape(row["product"])}</td>
          <td class="num">{row["orders"]}</td>
          <td class="num">{money(row["revenue"])}</td>
        </tr>"""
        for index, row in enumerate(data["top_products"], start=1)
    )

    day_rows = "\n".join(
        f"""
        <tr>
          <td>{pretty_day(row["day"])}</td>
          <td class="num">{row["orders"]}</td>
          <td class="num">{money(row["revenue"])}</td>
          <td class="bar-cell">
            <span class="bar" style="width:{row["revenue"] / max_day_revenue * 100:.1f}%"></span>
          </td>
        </tr>"""
        for row in data["per_day"]
    )

    order_rows = "\n".join(
        f"""
        <tr>
          <td class="muted">#{row["id"]:04d}</td>
          <td>{html.escape(row["created_at"])}</td>
          <td>{html.escape(row["customer"])}</td>
          <td>{html.escape(row["product"])}</td>
          <td class="num">{money(row["amount"])}</td>
        </tr>"""
        for row in data["orders"]
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Sales report {data["range"]["start"]} to {data["range"]["end"]}</title>
<style>
  :root {{
    --ink: #0f172a;
    --muted: #64748b;
    --line: #dbe3ee;
    --teal: #0d9488;
    --teal-soft: #ccfbf1;
    --amber: #f59e0b;
    --paper: #ffffff;
    --wash: #f6f9fc;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; }}
  body {{
    font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    color: var(--ink);
    font-size: 10.5pt;
    line-height: 1.45;
    background: var(--paper);
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 10px;
    padding-bottom: 10px;
    border-bottom: 3px solid var(--teal);
  }}
  .brand-mark {{
    width: 34px; height: 34px; border-radius: 9px;
    background: var(--ink); display: flex; align-items: center; justify-content: center;
  }}
  .brand-name {{ font-weight: 700; letter-spacing: .12em; font-size: 9pt; text-transform: uppercase; }}
  .brand-sub {{ color: var(--muted); font-size: 8.5pt; }}
  h1 {{ font-size: 24pt; margin: 20px 0 2px; letter-spacing: -.02em; }}
  .subtitle {{ color: var(--muted); font-size: 10pt; margin-bottom: 18px; }}
  .section-title {{
    font-size: 13pt; margin: 24px 0 8px; padding-bottom: 4px;
    border-bottom: 1px solid var(--line);
  }}
  .cards {{ display: flex; gap: 10px; margin-top: 6px; }}
  .card {{
    flex: 1; border: 1px solid var(--line); border-radius: 8px;
    padding: 12px 13px; background: var(--wash);
  }}
  .card .label {{ color: var(--muted); font-size: 8pt; text-transform: uppercase; letter-spacing: .08em; }}
  .card .value {{ font-size: 17pt; font-weight: 700; margin-top: 4px; }}
  .card .value.small {{ font-size: 12.5pt; }}
  .card.accent {{ background: var(--teal-soft); border-color: #99f6e4; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 4px; }}
  thead {{ display: table-header-group; }}
  tbody tr:nth-child(even) {{ background: #f8fafc; }}
  th {{
    text-align: left; font-size: 8pt; text-transform: uppercase; letter-spacing: .07em;
    color: var(--muted); border-bottom: 2px solid var(--line); padding: 6px 7px;
  }}
  td {{ padding: 5px 7px; border-bottom: 1px solid #edf2f7; vertical-align: top; }}
  tr {{ break-inside: avoid; page-break-inside: avoid; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .rank {{ color: var(--teal); font-weight: 700; width: 28px; }}
  .muted {{ color: var(--muted); }}
  .bar-cell {{ width: 38%; }}
  .bar {{ display: block; height: 7px; border-radius: 99px; background: var(--teal); min-width: 2px; }}
  .long-table {{ margin-top: 6px; }}
  .long-table th {{ background: var(--ink); color: #fff; border-bottom: none; }}
  .long-table thead tr {{ background: var(--ink); }}
  .note {{
    margin-top: 18px; color: var(--muted); font-size: 8.5pt;
    background: var(--wash); border-left: 3px solid var(--amber); padding: 8px 10px;
    break-inside: avoid;
  }}
  .avoid {{ break-inside: avoid; page-break-inside: avoid; }}
</style>
</head>
<body>
  <header class="brand">
    <div class="brand-mark" aria-hidden="true">
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="2" y="11" width="3" height="7" rx="1" fill="#2dd4bf"/>
        <rect x="8" y="7" width="3" height="11" rx="1" fill="#5eead4"/>
        <rect x="14" y="3" width="3" height="15" rx="1" fill="#f59e0b"/>
      </svg>
    </div>
    <div>
      <div class="brand-name">FlyRank · Backend</div>
      <div class="brand-sub">Automated sales reporting</div>
    </div>
  </header>

  <h1>Sales performance report</h1>
  <div class="subtitle">
    Daily trend: last {data["days"]} days ({pretty_day(data["range"]["start"])} – {pretty_day(data["range"]["end"])})
    · generated {generated.strftime("%d %b %Y, %H:%M UTC")}
  </div>

  <section class="cards avoid">
    <div class="card accent">
      <div class="label">Total orders</div>
      <div class="value">{data["totals"]["orders"]}</div>
    </div>
    <div class="card">
      <div class="label">Total revenue</div>
      <div class="value">{money(data["totals"]["revenue"])}</div>
    </div>
    <div class="card">
      <div class="label">Average order</div>
      <div class="value">{money(data["totals"]["average_order"])}</div>
    </div>
    <div class="card">
      <div class="label">Top product</div>
      <div class="value small">{html.escape(_top_product(data))}</div>
    </div>
  </section>

  <section class="avoid">
    <h2 class="section-title">Top 5 products by revenue</h2>
    <table>
      <thead>
        <tr><th>#</th><th>Product</th><th class="num">Orders</th><th class="num">Revenue</th></tr>
      </thead>
      <tbody>{top_rows}</tbody>
    </table>
  </section>

  <section class="avoid">
    <h2 class="section-title">Orders per day</h2>
    <table>
      <thead>
        <tr><th>Day</th><th class="num">Orders</th><th class="num">Revenue</th><th>Share of best day</th></tr>
      </thead>
      <tbody>{day_rows}</tbody>
    </table>
  </section>

  <section>
    <h2 class="section-title">All orders ({len(data["orders"])})</h2>
    <table class="long-table">
      <thead>
        <tr><th>Order</th><th>Placed at (UTC)</th><th>Customer</th><th>Product</th><th class="num">Amount</th></tr>
      </thead>
      <tbody>{order_rows}</tbody>
    </table>
  </section>

  <div class="note">
    Totals and the top-five list cover every order in the database. The daily table
    covers the last {data["days"]} days. This document was queried, rendered and
    stored by code; the PDF is the artifact, and the API hands out its link.
  </div>
</body>
</html>
"""
