# pulse

Turn your product metrics CSV into a stakeholder digest.

Every week PMs write the same update: what went up, what went down, what we're watching. Pulse takes your metrics export and writes it for you — in plain language, with anomaly detection, ready to paste into Slack or Notion.

```
$ python pulse.py metrics.csv --output weekly-update.md

[pulse] loaded metrics.csv
  columns (9): metric, w01, w02, w03, w04, w05, w06, w07, w08
  rows: 12

[pulse] checking for anomalies...
  found 1 anomaly to flag

[pulse] writing digest...

============================================================

## Weekly Metrics Digest — January 14, 2025

**Summary**: Activation improved significantly this week off the back of the onboarding
redesign, but retention at day 30 continues to soften — that's the story this week.

### What's Up
- **7-day activation rate**: +18% WoW (41% → 48%) — highest since August, aligns
  with onboarding changes shipped Jan 8
- **Weekly active users**: +6% WoW (12,400 → 13,100)
- **Feature adoption (export)**: +22% WoW — possibly driven by the new CSV button

### What's Down
- **Day-30 retention**: -4% WoW (31% → 29.8%) — third consecutive weekly decline,
  down 8 points from October peak
- **Support tickets / DAU**: +12% WoW — worth watching as WAU grows

### Flat or Unclear
- MRR: no meaningful change (+0.3% WoW)
- NPS: insufficient responses this week for a reliable score

### Watch List
- **Day-30 retention** — declining trend for 3 weeks. If this isn't an activation
  cohort quality issue it could indicate a core product problem. Needs investigation.
- **Support ticket rate** — uptick as user base grows could mean scaling pain.

---

### Data Anomalies Flagged
- **feature_adoption_export** `medium` — 22% WoW jump is large; verify it's not a
  tracking change before citing it in any external report
  *possible cause: tracking issue*
```

## usage

```bash
python pulse.py metrics.csv                      # print to stdout
python pulse.py metrics.csv --output digest.md   # save to file
python pulse.py metrics.csv --format slack       # Slack-friendly formatting
python pulse.py metrics.csv --no-anomaly-check   # skip anomaly detection
python pulse.py metrics.csv --date "Jan 14"      # custom date label
```

## CSV format

Pulse handles two common formats:

**Wide format** (most dashboard exports look like this):
```csv
metric,w01,w02,w03,w04,w05
7-day activation,0.38,0.41,0.39,0.41,0.48
day-30 retention,0.33,0.32,0.32,0.31,0.298
weekly active users,11200,11800,12100,12400,13100
```

**Long format:**
```csv
week,metric,value
2025-01-07,7-day activation,0.41
2025-01-07,day-30 retention,0.32
2025-01-14,7-day activation,0.48
```

Column headers don't need to be exact — pulse uses heuristics to figure out the structure.

## what it does

1. Loads your CSV
2. Runs a fast anomaly check (looks for 50%+ week-over-week swings, sudden spikes, etc.)
3. Writes a narrative digest with what moved, what to watch, and what's flat
4. Appends any flagged anomalies so you know before you share it

## setup

```bash
git clone https://github.com/asifmdo11y/pulse
cd pulse
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python pulse.py your-metrics.csv
```

## notes

The anomaly check uses Claude Haiku (fast and cheap) and the narrative uses Claude Opus. A typical weekly digest costs a few cents.

Pulse writes what the data shows — it won't invent causes or spin numbers. If something looks like a tracking issue it'll say so rather than explain it away.

---

authored by asif
