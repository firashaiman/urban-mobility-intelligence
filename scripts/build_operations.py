"""Build scheduled stop and segment metrics from local GTFS feeds."""

import argparse
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd


OUTPUT_COLUMNS = [
    "Route_id", "Transport_type", "Trip_id", "Arrival_time", "Departure_time",
    "Stop_id", "Stop_name", "Stop_lat", "Stop_lon", "Stop_search",
    "Next_Stop_Lat", "Next_Stop_Lon", "NextStopName", "Route_long_name",
    "Distance_km", "Dwell_Time_mins", "Travel_Time_Next_mins", "Average_Speed_kmh",
    "Service_Days", "Peak_Hour_Flag", "Time_of_Day",
    "Template_Trip_id", "Departure_Source",
]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]
WEEKEND = ["saturday", "sunday"]
PRASARANA_MODES = {"LRT": "LRT", "MRT": "MRT", "MRL": "MONORAIL", "BRT": "BRT"}
FEED_TYPES = ("prasarana", "ktmb", "basmy")
TIME_BANDS = [
    "Early Morning", "Morning Peak", "Mid-Day Off-Peak",
    "Evening Peak", "Late Night Off-Peak",
]


def read_table(directory: Path, name: str, columns: list[str]) -> pd.DataFrame:
    path = directory / f"{name}.txt"
    table = pd.read_csv(path, dtype="string", usecols=columns)[columns]
    # Text IDs preserve leading zeros and avoid float conversion during file import.
    for field in columns:
        if field.endswith("_id"):
            table[field] = table[field].str.strip()
            if table[field].fillna("").eq("").any():
                raise ValueError(f"{path} contains missing values in {field}.")
    return table


def service_days(directory: Path, services: pd.Series) -> pd.Series:
    if not (directory / "calendar.txt").is_file():
        return pd.Series(pd.NA, index=services.index, dtype="string")

    calendar = read_table(directory, "calendar", ["service_id", *WEEKDAYS, *WEEKEND])
    if calendar["service_id"].duplicated().any():
        raise ValueError(f"{directory}/calendar.txt has duplicate service IDs.")

    # Inspect the entire week so a Friday-only service is still classed as a
    # weekday service. Mixed weekday/weekend services get their own label.
    # Date exceptions are outside these recurring weekly labels.
    weekdays = calendar[WEEKDAYS].eq("1").any(axis=1)
    weekend = calendar[WEEKEND].eq("1").any(axis=1)
    label = pd.Series(pd.NA, index=calendar.index, dtype="string")
    label.loc[weekdays & ~weekend] = "Weekday"
    label.loc[~weekdays & weekend] = "Weekend/Holiday"
    label.loc[weekdays & weekend] = "Weekday and Weekend"
    return services.map(dict(zip(calendar["service_id"], label))).astype("string")


def seconds_since_service_start(times: pd.Series) -> pd.Series:
    # GTFS hours can exceed 23. Keep those hours for duration calculations
    # so a trip crossing midnight stays in chronological order.
    parts = times.str.strip().str.extract(r"^(\d+):([0-5]\d):([0-5]\d)$").astype(float)
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def format_service_time(value: float) -> str:
    if pd.isna(value):
        return ""
    hours, remainder = divmod(int(value), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def expand_frequencies(directory: Path, times: pd.DataFrame) -> pd.DataFrame:
    times = times.assign(Template_Trip_id=times["trip_id"], Departure_Source="Timetable")
    path = directory / "frequencies.txt"
    if not path.is_file():
        return times

    frequencies = pd.read_csv(path, dtype="string")
    required = {"trip_id", "start_time", "end_time", "headway_secs"}
    if not required.issubset(frequencies.columns):
        raise ValueError(f"{path} is missing required frequency fields.")
    if frequencies.empty:
        return times
    frequencies["trip_id"] = frequencies["trip_id"].str.strip()
    frequencies["start"] = seconds_since_service_start(frequencies["start_time"])
    frequencies["end"] = seconds_since_service_start(frequencies["end_time"])
    frequencies["headway"] = pd.to_numeric(frequencies["headway_secs"], errors="raise")
    if "exact_times" not in frequencies:
        frequencies["exact_times"] = "0"
    frequencies["exact_times"] = frequencies["exact_times"].fillna("0").str.strip()
    invalid = (
        frequencies[["start", "end", "headway"]].isna().any(axis=1)
        | frequencies["end"].le(frequencies["start"])
        | frequencies["headway"].le(0)
        | ~frequencies["headway"].mod(1).eq(0)
        | ~frequencies["exact_times"].isin(["0", "1"])
    )
    if invalid.any() or not frequencies["trip_id"].isin(times["trip_id"]).all():
        raise ValueError(f"{path} contains an invalid frequency window or unmatched trip.")

    frequencies = frequencies.sort_values(["trip_id", "start"])
    previous_end = frequencies.groupby("trip_id")["end"].shift()
    if frequencies["start"].lt(previous_end).any():
        raise ValueError(f"{path} contains overlapping frequency windows.")

    templates = times[times["trip_id"].isin(frequencies["trip_id"])]
    starts = templates.sort_values("stop_sequence").drop_duplicates("trip_id")
    start_times = seconds_since_service_start(starts["departure_time"])
    if start_times.isna().any():
        raise ValueError(f"{directory} has a frequency template missing its first departure.")
    template_starts = dict(zip(starts["trip_id"], start_times))

    departures = [
        (row.trip_id, start, start - template_starts[row.trip_id],
         "Exact frequency" if row.exact_times == "1" else "Estimated headway")
        for row in frequencies.itertuples(index=False)
        for start in range(int(row.start), int(row.end), int(row.headway))
    ]
    instances = pd.DataFrame(
        departures, columns=["trip_id", "instance_start", "offset", "source"]
    )
    expanded = templates.merge(instances, on="trip_id", validate="many_to_many")
    for field in ("arrival_time", "departure_time"):
        seconds = seconds_since_service_start(expanded[field]) + expanded["offset"]
        expanded[field] = seconds.map(format_service_time).astype("string")
    expanded["Departure_Source"] = expanded["source"]
    expanded["trip_id"] = (
        expanded["trip_id"] + "__freq_" + expanded["instance_start"].astype("string")
    )
    if expanded["trip_id"].isin(times["trip_id"]).any():
        raise ValueError(f"{path} generated a trip identifier already present in the feed.")
    return pd.concat(
        [times[~times["trip_id"].isin(frequencies["trip_id"])], expanded[times.columns]],
        ignore_index=True,
    )


def straight_line_km(lat: float, lon: float, next_lat: float, next_lon: float) -> float:
    if any(pd.isna(value) for value in (lat, lon, next_lat, next_lon)):
        return float("nan")
    lat, lon, next_lat, next_lon = map(radians, (lat, lon, next_lat, next_lon))
    term = sin((next_lat - lat) / 2) ** 2 + cos(lat) * cos(next_lat) * sin(
        (next_lon - lon) / 2
    ) ** 2
    return 6371 * 2 * asin(sqrt(min(1, term)))


def build_feed(feed_type: str, directory: Path) -> pd.DataFrame:
    times = read_table(
        directory, "stop_times",
        ["trip_id", "stop_id", "stop_sequence", "arrival_time", "departure_time"],
    )
    trips = read_table(directory, "trips", ["trip_id", "route_id", "service_id"])
    stops = read_table(directory, "stops", ["stop_id", "stop_name", "stop_lat", "stop_lon"])
    route_columns = ["route_id", "route_long_name"]
    if feed_type == "prasarana":
        route_columns.append("category")
    routes = read_table(directory, "routes", route_columns)

    times["stop_sequence"] = pd.to_numeric(times["stop_sequence"], errors="raise").astype("Int64")
    if times["stop_sequence"].isna().any() or times.duplicated(["trip_id", "stop_sequence"]).any():
        raise ValueError(f"{directory}/stop_times.txt has missing or duplicate trip sequences.")

    # Join from stop times to the trip, route and stop lookup tables. The
    # many-to-one checks guard against duplicate lookup keys inflating the row count.
    records = times.merge(trips, on="trip_id", how="left", validate="many_to_one")
    records = records.merge(routes, on="route_id", how="left", validate="many_to_one")
    records = records.merge(stops, on="stop_id", how="left", validate="many_to_one")
    for field, keys in (
        ("trip_id", trips["trip_id"]), ("route_id", routes["route_id"]),
        ("stop_id", stops["stop_id"]),
    ):
        if not records[field].isin(keys).all():
            raise ValueError(f"{directory} contains stop records with an unmatched {field}.")

    records = expand_frequencies(directory, records)

    if feed_type == "prasarana":
        records["Transport_type"] = records["category"].str.strip().str.upper().map(
            PRASARANA_MODES
        )
        if records["Transport_type"].isna().any():
            raise ValueError(f"{directory}/routes.txt contains an unsupported Prasarana category.")
    else:
        records["Transport_type"] = {"ktmb": "KTM", "basmy": "myBas"}[feed_type]

    records["Service_Days"] = service_days(directory, records["service_id"])
    records["stop_lat"] = pd.to_numeric(records["stop_lat"], errors="coerce")
    records["stop_lon"] = pd.to_numeric(records["stop_lon"], errors="coerce")
    records["stop_lat"] = records["stop_lat"].where(records["stop_lat"].between(-90, 90))
    records["stop_lon"] = records["stop_lon"].where(records["stop_lon"].between(-180, 180))
    records = records.sort_values(["trip_id", "stop_sequence"], ignore_index=True)
    records["arrival_seconds"] = seconds_since_service_start(records["arrival_time"])
    departure_seconds = seconds_since_service_start(records["departure_time"])

    # Shift within each trip to pair every stop with the next stop. The last
    # stop has no following segment, so its segment metrics stay empty.
    following = records.groupby("trip_id", sort=False)[
        ["stop_name", "stop_lat", "stop_lon", "arrival_seconds"]
    ].shift(-1)
    records["NextStopName"] = following["stop_name"]
    records["Next_Stop_Lat"] = following["stop_lat"]
    records["Next_Stop_Lon"] = following["stop_lon"]
    records["Distance_km"] = [
        straight_line_km(*coords)
        for coords in zip(
            records["stop_lat"], records["stop_lon"],
            records["Next_Stop_Lat"], records["Next_Stop_Lon"],
        )
    ]
    dwell_mins = (departure_seconds - records["arrival_seconds"]) / 60
    travel_mins = (following["arrival_seconds"] - departure_seconds) / 60
    records["Dwell_Time_mins"] = dwell_mins.where(dwell_mins.ge(0))
    records["Travel_Time_Next_mins"] = travel_mins.where(travel_mins.ge(0))
    # Straight-line distance and scheduled travel time yield an estimated
    # segment speed. A zero travel time has no defined speed.
    records["Average_Speed_kmh"] = (
        records["Distance_km"] * 60 / travel_mins.where(travel_mins.gt(0))
    ).round(2)

    # Use the clock hour only for display bands, including after-midnight
    # services.
    clock_hours = (records["arrival_seconds"] / 3600) % 24
    bands = pd.cut(
        clock_hours, bins=[0, 7, 10, 17, 20, 24], labels=TIME_BANDS, right=False
    ).astype("string").fillna("Unknown")
    # Retain both column names so the output follows the original export schema.
    blank_bands = pd.Series(pd.NA, index=records.index, dtype="string")
    records["Peak_Hour_Flag"] = blank_bands if feed_type == "ktmb" else bands
    records["Time_of_Day"] = bands if feed_type == "ktmb" else blank_bands
    records["Stop_search"] = (
        records["stop_name"] + " Bus Stop"
        if feed_type == "basmy"
        else records["Transport_type"].astype("string") + " " + records["stop_name"]
    )

    records = records.rename(
        columns={
            "route_id": "Route_id", "trip_id": "Trip_id", "stop_id": "Stop_id",
            "route_long_name": "Route_long_name", "stop_name": "Stop_name",
            "stop_lat": "Stop_lat", "stop_lon": "Stop_lon", "arrival_time": "Arrival_time",
            "departure_time": "Departure_time",
        }
    )
    return records[OUTPUT_COLUMNS]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", nargs=2, action="append", required=True,
        metavar=("FEED_TYPE", "GTFS_DIRECTORY"),
        help="Use prasarana, ktmb or basmy. Repeat to include additional feeds.",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        frames = []
        for feed_type, directory in args.source:
            if feed_type not in FEED_TYPES:
                raise ValueError(f"Unknown feed type {feed_type}. Choose from {', '.join(FEED_TYPES)}.")
            source = Path(directory)
            if args.output.resolve() in {path.resolve() for path in source.glob("*.txt")}:
                raise ValueError("The output path must differ from all GTFS input files.")
            frames.append(build_feed(feed_type, source))
        result = pd.concat(frames, ignore_index=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        result.to_csv(args.output, index=False)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    print(f"Wrote {len(result):,} schedule records to {args.output}")


if __name__ == "__main__":
    main()
