"""Event timeline and Olympic venue map."""

from typing import Any

import gradio as gr
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from filters import apply_filters


ALL_DATES = "All dates"
MAX_TIMELINE_ROWS = 150
ALL_MEDAL_TYPES = {"Gold", "Silver", "Bronze"}


def _medal_selection(medals: list[str] | None) -> set[str] | None:
    if medals is None:
        return None
    return {
        str(value).strip().title().removesuffix(" Medal")
        for value in medals
        if str(value).strip()
    }


def _filtered_schedule_source(
    data: dict[str, pd.DataFrame],
    nocs: list[str] | None,
    sports: list[str] | None,
    medals: list[str] | None,
) -> pd.DataFrame:
    schedule = apply_filters(data["schedules"], sports=sports)
    medal_selection = _medal_selection(medals)
    nocs_selected = bool(nocs)
    medal_subset = medal_selection is not None and medal_selection != ALL_MEDAL_TYPES
    if not nocs_selected and not medal_subset:
        return schedule

    medalists = apply_filters(
        data["medallists"], nocs=nocs, sports=sports, medals=medals
    )
    medalists = medalists[medalists["is_medallist"].fillna(False)]
    event_pairs = set(
        zip(medalists["discipline"].astype(str), medalists["event"].astype(str))
    )
    matches = [
        (str(discipline), str(event)) in event_pairs
        for discipline, event in zip(schedule["discipline"], schedule["event"])
    ]
    return schedule.loc[matches].copy()


def _default_day(schedule: pd.DataFrame) -> str:
    if schedule.empty:
        return ALL_DATES
    counts = schedule["day"].dropna().astype(str).value_counts()
    return str(counts.index[0]) if not counts.empty else ALL_DATES


def _schedule_day_choices(schedule: pd.DataFrame) -> list[str]:
    days = sorted(schedule["day"].dropna().astype(str).unique())
    return [ALL_DATES, *days]


def prepare_schedule_rows(
    data: dict[str, pd.DataFrame],
    nocs: list[str] | None = None,
    sports: list[str] | None = None,
    medals: list[str] | None = None,
    day: str | None = None,
    max_rows: int = MAX_TIMELINE_ROWS,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Prepare a bounded timeline, retaining rows without event metadata."""
    schedule = _filtered_schedule_source(data, nocs, sports, medals)
    if day and day != ALL_DATES:
        schedule = schedule[schedule["day"].astype("string") == str(day)]

    missing_ends = int(schedule["end_date"].isna().sum())
    schedule["end_estimated"] = schedule["end_date"].isna()
    missing_end_rows = schedule["end_date"].isna() & schedule["start_date"].notna()
    schedule.loc[missing_end_rows, "end_date"] = (
        schedule.loc[missing_end_rows, "start_date"] + pd.to_timedelta(60, unit="s")
    )
    invalid_duration = schedule["end_date"].notna() & (
        schedule["end_date"] < schedule["start_date"]
    )
    missing_starts = int(schedule["start_date"].isna().sum())
    invalid_durations = int(invalid_duration.sum())
    schedule = schedule[
        schedule["start_date"].notna()
        & schedule["end_date"].notna()
        & ~invalid_duration
    ].copy()

    schedule["is_medal_event"] = (
        pd.to_numeric(schedule["event_medal"], errors="coerce").fillna(0) > 0
    )
    label_columns = ("discipline", "event", "phase")
    schedule["timeline_label"] = schedule.apply(
        lambda row: " - ".join(
            dict.fromkeys(
                str(row[column]).strip()
                for column in label_columns
                if pd.notna(row[column]) and str(row[column]).strip()
            )
        )
        or "Scheduled event",
        axis=1,
    )
    schedule["sport_label"] = schedule["discipline"].fillna("Unspecified")
    schedule["venue_label"] = schedule["venue"].fillna("Unspecified")

    available_rows = len(schedule)
    truncated = max(0, available_rows - max_rows)
    if truncated:
        medal_rows = schedule[schedule["is_medal_event"]].sort_values("start_date")
        other_rows = schedule[~schedule["is_medal_event"]].sort_values("start_date")
        schedule = pd.concat(
            [medal_rows.head(max_rows), other_rows.head(max(0, max_rows - len(medal_rows.head(max_rows))))],
            ignore_index=True,
        )
    schedule = schedule.sort_values("start_date").head(max_rows).copy()
    missing_metadata = int(schedule["sport_code"].isna().sum())
    stats = {
        "available": available_rows,
        "shown": len(schedule),
        "truncated": truncated,
        "missing_ends": missing_ends,
        "missing_starts": missing_starts,
        "invalid_durations": invalid_durations,
        "missing_metadata": missing_metadata,
        "medal_events": int(schedule["is_medal_event"].sum()),
    }
    return schedule, stats


def build_timeline_figure(
    schedule: pd.DataFrame,
    color_by: str = "Sport",
    day: str | None = None,
) -> go.Figure:
    if schedule.empty:
        figure = go.Figure()
        figure.add_annotation(
            text="No scheduled events match the selected filters.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
        return figure

    color_column = "venue_label" if color_by == "Venue" else "sport_label"
    figure = px.timeline(
        schedule,
        x_start="start_date",
        x_end="end_date",
        y="timeline_label",
        color=color_column,
        hover_name="timeline_label",
        hover_data={
            "start_date": True,
            "end_date": True,
            "end_estimated": True,
            "sport_label": True,
            "venue_label": True,
            "is_medal_event": True,
        },
        title=f"Competition schedule - {day or ALL_DATES}",
        labels={
            "start_date": "Start",
            "end_date": "End",
            "end_estimated": "End shown as marker",
            "sport_label": "Sport",
            "venue_label": "Venue",
            "is_medal_event": "Medal event",
        },
    )
    medal_events = schedule[schedule["is_medal_event"]]
    if not medal_events.empty:
        figure.add_trace(
            go.Scatter(
                x=medal_events["start_date"],
                y=medal_events["timeline_label"],
                mode="markers",
                name="Medal event",
                marker={
                    "symbol": "star",
                    "color": "#fbbf24",
                    "size": 11,
                    "line": {"color": "#78350f", "width": 1},
                },
                hovertemplate="Medal event<br>%{y}<extra></extra>",
            )
        )
    figure.update_yaxes(autorange="reversed", title="")
    figure.update_layout(
        xaxis_title="Scheduled time (UTC)",
        legend_title_text=color_by,
        margin={"l": 10, "r": 10, "t": 55, "b": 10},
    )
    return figure


def schedule_caption(stats: dict[str, int]) -> str:
    message = (
        f"Showing {stats['shown']} of {stats['available']} matching schedule rows "
        f"(maximum {MAX_TIMELINE_ROWS}). Medal events are marked with gold stars."
    )
    if stats["truncated"]:
        message += f" {stats['truncated']} rows were omitted by the display limit."
    if stats["missing_ends"]:
        message += (
            f" {stats['missing_ends']} start-only rows use a one-minute display "
            "marker because the source has no end time."
        )
    if stats["invalid_durations"]:
        message += (
            f" {stats['invalid_durations']} rows with end times before their starts "
            "were omitted."
        )
    if stats["missing_metadata"]:
        message += (
            f" {stats['missing_metadata']} shown rows have no matching event metadata; "
            "their labels use the schedule's available fields."
        )
    return message


def build_venue_map(
    data: dict[str, pd.DataFrame],
    sports: list[str] | None = None,
    view: str = "All venues",
) -> go.Figure:
    venues = apply_filters(data["venues"], sports=sports)
    if view == "Paris / Île-de-France only":
        paris_region = venues["latitude"].between(48.5, 49.2) & venues[
            "longitude"
        ].between(1.5, 3.5)
        venues = venues[paris_region].copy()

    if venues.empty:
        figure = go.Figure()
        figure.add_annotation(
            text="No venues match the selected filters.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
        return figure

    venues["sports_display"] = venues["sports"].map(
        lambda items: ", ".join(items) if isinstance(items, list) and items else "N/A"
    )
    venues["start_display"] = venues["date_start"].dt.strftime("%Y-%m-%d").fillna("N/A")
    venues["end_display"] = venues["date_end"].dt.strftime("%Y-%m-%d").fillna("N/A")
    figure = px.scatter_map(
        venues,
        lat="latitude",
        lon="longitude",
        color="confidence",
        hover_name="venue",
        hover_data={
            "sports_display": True,
            "start_display": True,
            "end_display": True,
            "confidence": True,
            "latitude": False,
            "longitude": False,
        },
        color_discrete_map={"high": "#2563eb", "low": "#dc2626"},
        map_style="open-street-map",
        title=f"Paris 2024 venues - {view}",
        labels={
            "sports_display": "Sports",
            "start_display": "Dates from",
            "end_display": "Dates to",
            "confidence": "Coordinate confidence",
        },
        zoom=3 if view == "All venues" else 8,
    )
    latitude_padding = max(
        (venues["latitude"].max() - venues["latitude"].min()) * 0.1, 0.2
    )
    longitude_padding = max(
        (venues["longitude"].max() - venues["longitude"].min()) * 0.1, 0.2
    )
    figure.update_layout(
        map={
            "bounds": {
                "west": float(venues["longitude"].min() - longitude_padding),
                "east": float(venues["longitude"].max() + longitude_padding),
                "south": float(venues["latitude"].min() - latitude_padding),
                "north": float(venues["latitude"].max() + latitude_padding),
            }
        },
        legend_title_text="Coordinate confidence",
        margin={"l": 0, "r": 0, "t": 45, "b": 0},
    )
    return figure


def venue_map_caption(
    data: dict[str, pd.DataFrame],
    sports: list[str] | None = None,
    view: str = "All venues",
) -> str:
    venues = apply_filters(data["venues"], sports=sports)
    if view == "Paris / Île-de-France only":
        venues = venues[
            venues["latitude"].between(48.5, 49.2)
            & venues["longitude"].between(1.5, 3.5)
        ]
    low_confidence = int((venues["confidence"] == "low").sum())
    return (
        f"Showing {len(venues)} venues. Red markers indicate low-confidence "
        f"coordinates ({low_confidence} currently shown); verify these before relying "
        "on exact venue placement. NOC and medal filters cannot narrow venue locations "
        "because the source has no athlete-to-venue mapping."
    )


def build(
    data: dict[str, pd.DataFrame],
    noc_filter: gr.Component,
    sport_filter: gr.Component,
    medal_filter: gr.Component,
) -> None:
    """Create the Competition Arena tab and bind it to global filters."""
    initial_source = _filtered_schedule_source(data, None, None, ["Gold", "Silver", "Bronze"])
    day_choices = _schedule_day_choices(initial_source)
    initial_day = _default_day(initial_source)
    initial_rows, initial_stats = prepare_schedule_rows(
        data, day=initial_day, medals=["Gold", "Silver", "Bronze"]
    )
    initial_timeline = build_timeline_figure(initial_rows, "Sport", initial_day)
    initial_map = build_venue_map(data)

    with gr.Column():
        with gr.Row():
            day_filter = gr.Dropdown(
                choices=day_choices,
                label="Schedule day",
                value=initial_day,
                filterable=False,
            )
            color_filter = gr.Radio(
                choices=["Sport", "Venue"],
                label="Timeline color",
                value="Sport",
            )
        gr.Markdown(
            "A country or medal-type selection narrows the schedule to events with a "
            "matching medal result; it is not a complete participation schedule."
        )
        timeline_plot = gr.Plot(
            value=initial_timeline,
            label="Event schedule",
        )
        timeline_note = gr.Markdown(schedule_caption(initial_stats))
        with gr.Row():
            venue_view = gr.Radio(
                choices=["All venues", "Paris / Île-de-France only"],
                label="Map extent",
                value="All venues",
            )
        venue_map = gr.Plot(value=initial_map, label="Venue map")
        venue_note = gr.Markdown(venue_map_caption(data))

    def update_global_filters(
        nocs: list[str] | None,
        sports: list[str] | None,
        medals: list[str] | None,
        day: str | None,
        color_by: str,
        map_view: str,
    ) -> tuple[dict[str, Any], go.Figure, str, go.Figure, str]:
        source = _filtered_schedule_source(data, nocs, sports, medals)
        choices = _schedule_day_choices(source)
        selected_day = day if day in choices else _default_day(source)
        rows, stats = prepare_schedule_rows(
            data, nocs, sports, medals, selected_day
        )
        return (
            gr.update(choices=choices, value=selected_day),
            build_timeline_figure(rows, color_by, selected_day),
            schedule_caption(stats),
            build_venue_map(data, sports, map_view),
            venue_map_caption(data, sports, map_view),
        )

    def update_timeline(
        nocs: list[str] | None,
        sports: list[str] | None,
        medals: list[str] | None,
        day: str | None,
        color_by: str,
    ) -> tuple[go.Figure, str]:
        rows, stats = prepare_schedule_rows(data, nocs, sports, medals, day)
        return build_timeline_figure(rows, color_by, day), schedule_caption(stats)

    def update_map(sports: list[str] | None, map_view: str) -> tuple[go.Figure, str]:
        return (
            build_venue_map(data, sports, map_view),
            venue_map_caption(data, sports, map_view),
        )

    for filter_component in (noc_filter, sport_filter, medal_filter):
        filter_component.change(
            update_global_filters,
            inputs=[
                noc_filter,
                sport_filter,
                medal_filter,
                day_filter,
                color_filter,
                venue_view,
            ],
            outputs=[day_filter, timeline_plot, timeline_note, venue_map, venue_note],
        )

    for local_filter in (day_filter, color_filter):
        local_filter.change(
            update_timeline,
            inputs=[noc_filter, sport_filter, medal_filter, day_filter, color_filter],
            outputs=[timeline_plot, timeline_note],
        )
    venue_view.change(
        update_map,
        inputs=[sport_filter, venue_view],
        outputs=[venue_map, venue_note],
    )
