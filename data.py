"""Load and clean the Paris 2024 Olympic datasets."""

import ast
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd


DATA_DIR = Path(__file__).resolve().parent / "data"
AS_OF_DATE = pd.Timestamp("2024-07-26")
MEDAL_COLUMNS = ("Gold Medal", "Silver Medal", "Bronze Medal")


def _parse_list(value: Any, column: str, row_number: int) -> list[str]:
    if isinstance(value, (list, tuple)):
        parsed = value
    elif value is None or pd.isna(value) or value == "":
        return []
    elif isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
        except (SyntaxError, ValueError) as error:
            stripped = value.strip()
            if (
                stripped.startswith("[")
                and stripped.endswith("]")
                and "," not in stripped[1:-1]
            ):
                parsed = [stripped[1:-1].strip()]
            else:
                raise ValueError(
                    f"Invalid serialized list in {column} at data row {row_number}"
                ) from error
    else:
        raise ValueError(f"Unexpected value in {column} at data row {row_number}")

    if not isinstance(parsed, (list, tuple)):
        raise ValueError(f"Expected a list in {column} at data row {row_number}")
    return [str(item).strip() for item in parsed if str(item).strip()]


def _parse_bool(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().str.lower().map(
        {"true": True, "false": False, "1": True, "0": False}
    ).astype("boolean")


def _clean_medal_type(series: pd.Series) -> pd.Series:
    return (
        series.astype("string")
        .str.replace(r"\s+Medal$", "", regex=True)
        .str.strip()
        .str.title()
    )


def _read_csv(name: str) -> pd.DataFrame:
    path = DATA_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Required dataset not found: {path}")
    return pd.read_csv(path, low_memory=False)


def _parse_list_column(frame: pd.DataFrame, column: str) -> None:
    if column not in frame.columns:
        return
    frame[column] = [
        _parse_list(value, column, index + 2)
        for index, value in enumerate(frame[column])
    ]


def _age_on_date(birth_dates: pd.Series, as_of: pd.Timestamp) -> pd.Series:
    age = as_of.year - birth_dates.dt.year
    before_birthday = (birth_dates.dt.month > as_of.month) | (
        (birth_dates.dt.month == as_of.month) & (birth_dates.dt.day > as_of.day)
    )
    return (age - before_birthday.astype("Int64")).astype("Int64")


@lru_cache(maxsize=1)
def load_data() -> dict[str, pd.DataFrame]:
    """Return cached, cleaned source tables used by the analytics dashboard."""
    athletes = _read_csv("athletes.csv").drop_duplicates().copy()
    for column in ("disciplines", "events"):
        _parse_list_column(athletes, column)
    athletes["code"] = athletes["code"].astype("string")
    athletes["country_code"] = athletes["country_code"].astype("string")
    athletes["height"] = pd.to_numeric(athletes["height"], errors="coerce").replace(0, pd.NA)
    athletes["weight"] = pd.to_numeric(athletes["weight"], errors="coerce").replace(0, pd.NA)
    athletes["birth_date"] = pd.to_datetime(athletes["birth_date"], errors="coerce")
    athletes["age"] = _age_on_date(athletes["birth_date"], AS_OF_DATE)

    medallists = _read_csv("medallists.csv").drop_duplicates().copy()
    medallists["code_athlete"] = medallists["code_athlete"].astype("string")
    medallists["country_code"] = medallists["country_code"].astype("string")
    medallists["medal_type"] = _clean_medal_type(medallists["medal_type"])
    medallists["is_medallist"] = _parse_bool(medallists["is_medallist"])
    medallists["medal_date"] = pd.to_datetime(
        medallists["medal_date"], errors="coerce"
    )
    medallists["birth_date"] = pd.to_datetime(
        medallists["birth_date"], errors="coerce"
    )

    medals = _read_csv("medals.csv").drop_duplicates().copy()
    medals["code"] = medals["code"].astype("string")
    medals["country_code"] = medals["country_code"].astype("string")
    medals["medal_type"] = _clean_medal_type(medals["medal_type"])
    medals["medal_date"] = pd.to_datetime(medals["medal_date"], errors="coerce")

    medals_total = _read_csv("medals_total.csv").drop_duplicates().copy()
    medals_total["country_code"] = medals_total["country_code"].astype("string")
    for column in MEDAL_COLUMNS + ("Total",):
        medals_total[column] = (
            pd.to_numeric(medals_total[column], errors="coerce").fillna(0).astype(int)
        )

    events = _read_csv("events.csv").drop_duplicates().copy()
    events["sport"] = events["sport"].astype("string").str.strip()
    events["event"] = events["event"].astype("string").str.strip()
    events["sport_code"] = events["sport_code"].astype("string").str.strip()

    schedules = _read_csv("schedules.csv").drop_duplicates().copy()
    schedules["discipline"] = schedules["discipline"].astype("string").str.strip()
    schedules["event"] = schedules["event"].astype("string").str.strip()
    for column in ("start_date", "end_date"):
        schedules[column] = pd.to_datetime(
            schedules[column], errors="coerce", utc=True
        )
    event_metadata = events.rename(columns={"sport": "discipline"}).drop(
        columns=["tag"], errors="ignore"
    )
    schedules = schedules.merge(
        event_metadata,
        on=["discipline", "event"],
        how="left",
        validate="many_to_one",
        suffixes=("", "_event"),
    )

    nocs = _read_csv("nocs.csv").drop_duplicates().copy()
    nocs["code"] = nocs["code"].astype("string").str.strip()
    continent_mapping = _read_csv("noc_continent.csv").drop_duplicates().copy()
    continent_mapping["code"] = continent_mapping["code"].astype("string").str.strip()
    if nocs["code"].duplicated().any() or continent_mapping["code"].duplicated().any():
        raise ValueError("NOC codes must be unique before applying continent mappings")
    nocs = nocs.merge(
        continent_mapping,
        on="code",
        how="left",
        validate="one_to_one",
    )

    venues = _read_csv("venues.csv").drop_duplicates().copy()
    _parse_list_column(venues, "sports")
    for column in ("date_start", "date_end"):
        venues[column] = pd.to_datetime(venues[column], errors="coerce", utc=True)
    venue_coords = _read_csv("venue_coords.csv").drop_duplicates().copy()
    if venue_coords["venue"].duplicated().any():
        raise ValueError("Venue names must be unique in venue_coords.csv")
    venue_coords["latitude"] = pd.to_numeric(
        venue_coords["latitude"], errors="raise"
    )
    venue_coords["longitude"] = pd.to_numeric(
        venue_coords["longitude"], errors="raise"
    )
    venues = venues.merge(
        venue_coords,
        on="venue",
        how="left",
        validate="one_to_one",
    )

    return {
        "athletes": athletes,
        "medallists": medallists,
        "medals": medals,
        "medals_total": medals_total,
        "events": events,
        "schedules": schedules,
        "venues": venues,
        "nocs": nocs,
    }
