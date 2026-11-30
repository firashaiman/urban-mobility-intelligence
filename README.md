# Urban Mobility Intelligence

**A Big Data Dashboard Integrating GTFS Schedules and Commuter Sentiment in Malaysia**

Final-year project by **Muhammad Firas Haiman Bin Taha** · Bachelor of Information Technology (Hons.), Universiti Teknologi MARA

[View the portfolio case study](https://firashaiman.github.io/transit-insight.html)

## Problem and objectives

Public transport schedules are published across different operators, while commuter feedback is recorded separately in station reviews. This project brings both sources into a Power BI report so users can explore scheduled services alongside commuter ratings and sentiment.

- Standardize GTFS schedule data across KTMB, Prasarana, and selected BAS.MY networks in Peninsular Malaysia.
- Classify commuter review sentiment and present it alongside station ratings.
- Build an interactive report for exploring routes, modes, and scheduled activity by time of day.
- Evaluate the platform through a quasi-experimental pre/post study and user acceptance testing.

## Analytical workflow

1. **Prepare schedule data with Python and Pandas.** Join GTFS routes, trips, stops, stop times, and service calendars. Derive scheduled dwell and inter-stop travel times, then classify records by time period.
2. **Prepare and score reviews.** Join review exports to station metadata by `place_id`. Use NLTK VADER to score English translations where available, with the original review text as a fallback.
3. **Store and query analytical tables.** Use Hadoop HDFS for storage and Apache Hive for querying.
4. **Build the Power BI report.** Model the prepared data and use DAX measures to support interactive filtering and comparisons.

## Dashboard pages

| Page | What it covers |
|---|---|
| Overview | Summary of the transport and commuter feedback data |
| Operational Insights | Routes, stops, and schedule-derived metrics |
| Sentiment Analysis | Station ratings and review sentiment |
| Peak Hour Insights | Scheduled activity across time periods |
| User Manual | How to navigate and use the dashboard |

## Dashboard previews

These screenshots show the submitted FYP interface. In the original visuals, stop activity and trip counts reflect schedule records. Inter-stop speeds are estimates based on scheduled times and straight-line distances. Interpret the original rail time-band visuals in light of the [schedule validation](#schedule-validation) below.

### Overview

![Original Power BI overview with mode-level stop counts, average star ratings, and sentiment distribution](screenshots/overview.jpg)

### Operational Insights

![Original Power BI operational page with transport mode filters, a stop map, and schedule-derived segment metrics](screenshots/operational-insights.jpg)

## What the data shows

- The public-transit scope covers **LRT, MRT, KTM, Monorail, BRT, and BAS.MY**. BAS.MY appears in the schedule data. The station review charts cover the five rail and BRT modes.
- The review export contains **25,317 records across 309 unique place IDs** dated June 2012 to May 2026. MRT averaged **4.37 stars across 5,687 review records**. BRT averaged **3.76 stars across 106 records** but had a slightly higher mean scaled text score (**3.27 vs. 3.21**). Stars are given by reviewers, while VADER scores review text. The unequal sample sizes and small text-score gap preclude a reliable sentiment ranking.
- **13,689 records** had neither original nor translated review text and received the original pipeline’s zero sentiment score. The resulting neutral share includes missing text. A manual accuracy check by language and translation status is pending.

## Schedule validation

The Prasarana feed sample contains `frequencies.txt`. The schedule script now expands template trips into departures while retaining the template ID. A headway-based service with no exact timetable is explicitly labeled **Estimated headway**. In the tested feed sample, LRT, MRT, Monorail, and BRT each produced stop records in all five time bands after expansion.

![Rail time-band coverage after frequency expansion](screenshots/rail-time-band-coverage.png)

This coverage check uses the available feed sample. The original Power BI time-band findings are not carried forward. The expansion does not apply date-specific service exceptions, measure passengers, or measure actual speeds.

## Project documentation

- [Data sources and column definitions](docs/data-dictionary.md)
- [How to run the Python pipelines](docs/running-the-project.md)
- [Schedule processing script](scripts/build_operations.py)
- [Sentiment processing script](scripts/build_sentiment.py)

## Evaluation and limitations

The FYP evaluated the platform through a quasi-experimental pre/post study and user acceptance testing. Acceptance testing covered perceived ease of use, perceived usefulness, attitude, and behavioral intention. Participant counts and outcome scores are pending verification against the source evaluation records.

- GTFS describes planned service. The schedule metrics cannot measure actual ridership, delays, or cancellations.
- Coverage varies by operator and region. The available feeds and station reviews define the scope of the analysis.
- Review sentiment depends on which users leave feedback, the quality of translations, and how VADER handles context and mixed-language text.
- The raw Google Maps review exports are kept private. The public showcase presents aggregate findings while review-data permissions and the live report’s drill-through exposure are checked.

## Data source

Official GTFS feeds are published through [Malaysia’s Open Data Portal](https://developer.data.gov.my/realtime-api/gtfs-static.en) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Feeds may differ from the FYP snapshot. See the [GTFS frequency specification](https://gtfs.org/documentation/schedule/reference/#frequenciestxt) for the difference between exact and estimated departures.
