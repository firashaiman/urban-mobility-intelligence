# Urban Mobility Intelligence

Final-year project by **Muhammad Firas Haiman Bin Taha**, Universiti Teknologi MARA. The project combines Malaysia’s GTFS schedules and station reviews in Power BI to explore planned services and commuter feedback.

## What the data shows

- The public-transit scope covers **LRT, MRT, KTM, Monorail, BRT, and BAS.MY**. BAS.MY appears in the schedule data. The station review charts cover the five rail and BRT modes.
- The review export contains **25,317 records across 309 unique place IDs** dated June 2012 to May 2026. MRT averaged **4.37 stars across 5,687 review records**. BRT averaged **3.76 stars across 106 records** but had a slightly higher mean scaled text score (**3.27 vs. 3.21**). Stars are given by reviewers, while VADER scores review text. The unequal sample sizes and small text-score gap preclude a reliable sentiment ranking.
- **13,689 records** had neither original nor translated review text and received the original pipeline’s zero sentiment score. The resulting neutral share includes missing text. A manual accuracy check by language and translation status is pending.

## Schedule validation

The Prasarana feed sample contains `frequencies.txt`. The schedule script now expands template trips into departures while retaining the template ID. A headway-based service with no exact timetable is explicitly labelled **Estimated headway**. In the tested feed sample, LRT, MRT, Monorail, and BRT each produced stop records in all five time bands after expansion.

![Rail time-band coverage after frequency expansion](screenshots/rail-time-band-coverage.png)

This coverage check uses the available feed sample. The original Power BI time-band findings are not carried forward. The expansion does not apply date-specific service exceptions, measure passengers, or measure actual speeds.

## Methods and documentation

- [Run the Python pipelines](docs/running-the-project.md)
- [Data sources and column definitions](docs/data-dictionary.md)
- **Evaluation methods:** The FYP used a pre/post evaluation and user acceptance testing. Participant counts and outcome scores are pending verification against the source evaluation records.
- **Review data:** The pipeline matches review records to station metadata by place ID and prefers English translations before falling back to original text. Raw exports are kept private. The portfolio currently presents aggregate findings while review-data permissions and the public report’s drill-through exposure are checked.

## Data source

Official GTFS feeds are published through [Malaysia’s Open Data Portal](https://developer.data.gov.my/realtime-api/gtfs-static.en) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Feeds may differ from the FYP snapshot. See the [GTFS frequency specification](https://gtfs.org/documentation/schedule/reference/#frequenciestxt) for the difference between exact and estimated departures.
