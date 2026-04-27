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

