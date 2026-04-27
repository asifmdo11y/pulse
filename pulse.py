#!/usr/bin/env python3
"""
pulse - turn your product metrics CSV into a stakeholder digest

every week PMs write the same update: what moved, what didn't, what we're doing about it.
pulse reads your metrics data and writes that update for you.
"""

import os
import sys
import csv
import json
import argparse
from pathlib import Path
from datetime import datetime
from io import StringIO

import anthropic


NARRATIVE_PROMPT = """You are a senior product manager writing a weekly metrics update for stakeholders.

You have data for {metric_count} metric(s) over {week_count} week(s).

Here is the metrics data:

{data}

Write a clear, direct weekly digest. Your audience is the product team and leadership — they're
busy, they want to know what moved and what it means, not a data dump.

Format the output as follows (use markdown):

## Weekly Metrics Digest — {date}

**Summary**: [2 sentences max. What's the headline this week?]

### What's Up
[Metrics that improved, with percentage change and brief why if inferable. Bullet points.]

### What's Down
[Metrics that declined, with percentage change and brief why if inferable. Bullet points.]

### Flat or Unclear
[Metrics with no significant movement or unclear trend. 1 line max per metric.]

### Watch List
[1-3 metrics that need attention next week — either declining trend or approaching a threshold.
Be specific about what to watch and why.]

### Context / Notes
[Any anomalies, data quality issues, or things that need more investigation.
Skip this section if there's nothing to flag.]

Guidelines:
- Use concrete numbers, not vague phrases like "slightly increased"
- Calculate week-over-week % change where you have two consecutive weeks
- Flag if any metric looks like a data quality issue (sudden 10x jump, etc.)
- Keep the whole thing under 300 words
- Don't invent explanations you can't back up from the data
- If a metric name is cryptic, note it but don't pretend to know what it means
"""

ANOMALY_PROMPT = """Look at this metrics data and flag any anomalies.

{data}

An anomaly is:
- A week-over-week change greater than 50% in either direction
- A metric that was stable for weeks then suddenly spiked or dropped
- Missing data that might indicate a tracking issue
- Any pattern that looks suspicious

Return a JSON array of anomalies:
[
  {{
    "metric": "metric name",
    "anomaly": "description of what looks off",
    "severity": "high/medium/low",
    "possible_cause": "tracking issue / external event / genuine change / unknown"
  }}
]

If there are no anomalies, return an empty array [].
Return only valid JSON.
"""


def load_csv(path: Path) -> tuple[list[str], list[dict]]:
    """Returns (headers, rows) where rows are dicts."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        rows = list(reader)
    return list(headers), rows


def detect_structure(headers: list[str], rows: list[dict]) -> str:
    """
    Try to figure out if this is wide format (weeks as columns) or
    long format (week, metric, value as rows).
    """
    # look for date-like column headers
    date_cols = [h for h in headers if any(
        c in h.lower() for c in ["week", "date", "period", "w20", "w21", "w22", "jan", "feb", "mar", "q1", "q2"]
    )]
    if date_cols:
        return "wide"

    # look for a column that holds metric names
    low = [h.lower() for h in headers]
    if "metric" in low or "name" in low or "kpi" in low:
        return "long"

    # default to wide — it's more common for exported dashboards
    return "wide"


def pivot_to_narrative_table(headers: list[str], rows: list[dict]) -> str:
    """Turn the data into a clean text table for the prompt."""
    fmt = StringIO()
    fmt.write(",".join(headers) + "\n")
    for row in rows:
        fmt.write(",".join(str(row.get(h, "")) for h in headers) + "\n")
    return fmt.getvalue()


def detect_anomalies(client: anthropic.Anthropic, data: str) -> list[dict]:
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",  # cheaper model for this pass
        max_tokens=600,
        messages=[{
            "role": "user",
            "content": ANOMALY_PROMPT.format(data=data)
        }]
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    try:
        result = json.loads(raw)
        return result if isinstance(result, list) else []
    except json.JSONDecodeError:
        return []


def write_digest(client: anthropic.Anthropic, data: str, headers: list[str], rows: list[dict], date: str) -> str:
    # rough count of how many distinct metrics and time periods
    metric_count = len(rows) if len(headers) <= 3 else len(headers) - 1
    week_count = len(rows) if len(headers) > 3 else max(len(headers) - 1, 1)

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1200,
        messages=[{
            "role": "user",
            "content": NARRATIVE_PROMPT.format(
                metric_count=metric_count,
                week_count=week_count,
                data=data,
                date=date
            )
        }]
    )

    return message.content[0].text.strip()


def format_anomaly_section(anomalies: list[dict]) -> str:
    if not anomalies:
        return ""

    lines = ["\n---\n\n### Data Anomalies Flagged\n"]
    for a in anomalies:
        severity = a.get("severity", "unknown")
        lines.append(f"- **{a.get('metric', '?')}** `{severity}` — {a.get('anomaly', '')}")
        cause = a.get("possible_cause")
        if cause and cause != "unknown":
            lines.append(f"  *possible cause: {cause}*")

    return "\n".join(lines)


def print_data_preview(headers: list[str], rows: list[dict]):
    """Quick sanity-check print of what got loaded."""
    print(f"  columns ({len(headers)}): {', '.join(headers[:8])}{'...' if len(headers) > 8 else ''}")
    print(f"  rows: {len(rows)}")
    if rows:
        first = rows[0]
        sample = {k: first[k] for k in list(first.keys())[:4]}
        print(f"  sample row: {sample}")


def main():
    parser = argparse.ArgumentParser(
        description="pulse - turn your metrics CSV into a stakeholder digest"
    )
    parser.add_argument(
        "csv_file",
        help="path to your metrics CSV"
    )
    parser.add_argument(
        "--output", "-o",
        help="save digest to a markdown file"
    )
    parser.add_argument(
        "--date",
        default="",
        help="reporting date label (default: today)"
    )
    parser.add_argument(
        "--no-anomaly-check",
        action="store_true",
        help="skip the anomaly detection pass"
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "slack"],
        default="markdown",
        help="output format (default: markdown)"
    )
    args = parser.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("[pulse] ANTHROPIC_API_KEY not set")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"[pulse] file not found: {csv_path}")
        sys.exit(1)

    headers, rows = load_csv(csv_path)
    if not rows:
        print("[pulse] CSV appears empty")
        sys.exit(1)

    print(f"[pulse] loaded {csv_path.name}")
    print_data_preview(headers, rows)

    date_label = args.date or datetime.now().strftime("%B %d, %Y")
    data_str = pivot_to_narrative_table(headers, rows)

    # anomaly check first — cheaper model, fast
    anomalies = []
    if not args.no_anomaly_check:
        print("\n[pulse] checking for anomalies...", flush=True)
        anomalies = detect_anomalies(client, data_str)
        if anomalies:
            print(f"  found {len(anomalies)} anomaly/anomalies to flag")
        else:
            print("  no anomalies found")

    print("[pulse] writing digest...", flush=True)
    digest = write_digest(client, data_str, headers, rows, date_label)

    if anomalies:
        digest += format_anomaly_section(anomalies)

    if args.format == "slack":
        # basic markdown to Slack mrkdwn conversion
        digest = digest.replace("## ", "*").replace("### ", "*").replace("**", "*")

    print("\n" + "="*60 + "\n")
    print(digest)

    if args.output:
        out = Path(args.output)
        out.write_text(digest)
        print(f"\n[pulse] saved to {out}")


if __name__ == "__main__":
    main()
