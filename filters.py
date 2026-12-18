"""Shared filtering helpers used by each analytics tab."""

from collections.abc import Iterable

import pandas as pd


MEDAL_COLUMNS = ("Gold Medal", "Silver Medal", "Bronze Medal")


def _as_selection(values: Iterable[str] | None) -> set[str] | None:
    if values is None:
        return None
    selection = {str(value).strip() for value in values if str(value).strip()}
    return selection or None


def _normalise_medals(values: Iterable[str] | None) -> set[str] | None:
    if values is None:
        return None
    selection = {
        str(value).strip().title().removesuffix(" Medal")
        for value in values
        if str(value).strip()
    }
    return selection


def _values_match(value: object, selected: set[str]) -> bool:
    if isinstance(value, (list, tuple, set)):
        return bool({str(item).strip() for item in value} & selected)
    return str(value).strip() in selected


def apply_filters(
    df: pd.DataFrame,
    nocs: Iterable[str] | None = None,
    sports: Iterable[str] | None = None,
    medals: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Filter rows by NOC, sport, and medal type where those fields are available.

    Empty NOC or sport selections mean all values. An empty medal selection means
    no medal types, while ``None`` leaves medal data unchanged.
    """
    result = df.copy()
    noc_selection = _as_selection(nocs)
    sport_selection = _as_selection(sports)
    medal_selection = _normalise_medals(medals)

    if noc_selection:
        for column in ("country_code", "noc", "noc_code"):
            if column in result.columns:
                result = result[result[column].astype("string").isin(noc_selection)]
                break
        else:
            if {"code", "country"}.issubset(result.columns) and (
                "continent" in result.columns or "iso_alpha" in result.columns
            ):
                result = result[result["code"].astype("string").isin(noc_selection)]

    if sport_selection:
        for column in ("discipline", "sport", "disciplines", "sports"):
            if column in result.columns:
                result = result[
                    result[column].map(
                        lambda value: _values_match(value, sport_selection)
                    )
                ]
                break

    if medal_selection is not None:
        if "medal_type" in result.columns:
            result = result[
                result["medal_type"]
                .astype("string")
                .str.strip()
                .str.title()
                .str.replace(r"\s+Medal$", "", regex=True)
                .isin(medal_selection)
            ]
        elif any(column in result.columns for column in MEDAL_COLUMNS):
            for column in MEDAL_COLUMNS:
                if column not in result.columns:
                    result[column] = 0
                elif column.removesuffix(" Medal") not in medal_selection:
                    result[column] = 0
            result["Total"] = result[list(MEDAL_COLUMNS)].sum(axis=1)

    return result.copy()


def filtered_country_medals(
    medals_total: pd.DataFrame,
    medal_records: pd.DataFrame,
    nocs: Iterable[str] | None = None,
    sports: Iterable[str] | None = None,
    medals: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Return official totals, recalculated from event medals for sport subsets."""
    official = apply_filters(medals_total, nocs=nocs, medals=medals)
    sport_selection = _as_selection(sports)
    available_sports = set(medal_records["discipline"].dropna().astype(str))
    if not sport_selection or sport_selection >= available_sports:
        return official

    selected_records = apply_filters(
        medal_records,
        nocs=nocs,
        sports=sport_selection,
        medals=medals,
    )
    result = official.copy()
    for column in MEDAL_COLUMNS:
        result[column] = 0

    counts = (
        selected_records.groupby(["country_code", "medal_type"])
        .size()
        .unstack(fill_value=0)
    )
    for medal_type in ("Gold", "Silver", "Bronze"):
        column = f"{medal_type} Medal"
        if medal_type in counts.columns:
            mapped_counts = result["country_code"].map(counts[medal_type])
            result[column] = mapped_counts.fillna(0).astype(int)
    result["Total"] = result[list(MEDAL_COLUMNS)].sum(axis=1)
    return result
