"""Athlete profiles and demographic analytics."""

from html import escape
from typing import Any

import gradio as gr
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from filters import apply_filters


MEDAL_TYPES = {"Gold", "Silver", "Bronze"}


def _medal_selection(medals: list[str] | None) -> set[str] | None:
    if medals is None:
        return None
    return {
        str(value).strip().title().removesuffix(" Medal")
        for value in medals
        if str(value).strip()
    }


def prepare_athlete_demographics(
    data: dict[str, pd.DataFrame],
    nocs: list[str] | None = None,
    sports: list[str] | None = None,
    medals: list[str] | None = None,
) -> pd.DataFrame:
    """Return athletes matching global filters, including medal-type scope."""
    athletes = apply_filters(data["athletes"], nocs=nocs, sports=sports)
    selection = _medal_selection(medals)
    if selection is None or selection == MEDAL_TYPES:
        return athletes

    medalists = apply_filters(
        data["medallists"], nocs=nocs, sports=sports, medals=medals
    )
    medalist_codes = set(
        medalists.loc[
            medalists["is_medallist"].fillna(False), "code_athlete"
        ].astype(str)
    )
    return athletes[athletes["code"].astype(str).isin(medalist_codes)].copy()


def _is_missing(value: Any) -> bool:
    return value is None or (not isinstance(value, (list, tuple)) and pd.isna(value))


def _display_value(value: Any) -> str:
    if _is_missing(value):
        return "N/A"
    return str(value).strip() or "N/A"


def _format_measure(value: Any, unit: str) -> str:
    if _is_missing(value):
        return "N/A"
    numeric = float(value)
    formatted = str(int(numeric)) if numeric.is_integer() else f"{numeric:g}"
    return f"{formatted} {unit}"


def _initials(name: str) -> str:
    parts = [part for part in name.split() if part]
    if not parts:
        return "NA"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return f"{parts[0][0]}{parts[1][0]}".upper()


def build_profile_card(
    data: dict[str, pd.DataFrame],
    athlete_code: str | None,
    medals: list[str] | None = None,
    nocs: list[str] | None = None,
    sports: list[str] | None = None,
) -> str:
    """Build an escaped HTML athlete card with a generated initials avatar."""
    if athlete_code is None:
        return (
            '<div class="athlete-card-empty">Search for an athlete to view their '
            "profile.</div>"
        )

    matches = data["athletes"][data["athletes"]["code"].astype(str) == str(athlete_code)]
    if matches.empty:
        return '<div class="athlete-card-empty">Athlete not found.</div>'
    athlete = matches.iloc[0]
    name = _display_value(athlete.get("name_tv"))
    if name == "N/A":
        name = _display_value(athlete.get("name"))
    initials = escape(_initials(name if name != "N/A" else ""))
    country = _display_value(athlete.get("country"))
    noc = _display_value(athlete.get("country_code"))
    country_label = f"{country} ({noc})" if country != "N/A" else noc
    disciplines = athlete.get("disciplines")
    disciplines_text = (
        ", ".join(str(item) for item in disciplines)
        if isinstance(disciplines, (list, tuple)) and disciplines
        else "N/A"
    )

    details = [
        ("Country / NOC", country_label),
        ("Gender", _display_value(athlete.get("gender"))),
        ("Age (2024-07-26)", _display_value(athlete.get("age"))),
        ("Height", _format_measure(athlete.get("height"), "cm")),
        ("Weight", _format_measure(athlete.get("weight"), "kg")),
        ("Coach", _display_value(athlete.get("coach"))),
        ("Disciplines", disciplines_text),
    ]
    detail_html = "".join(
        f"<div class='athlete-detail'><dt>{escape(label)}</dt>"
        f"<dd>{escape(value)}</dd></div>"
        for label, value in details
    )

    medals_frame = data["medallists"]
    medals_frame = medals_frame[
        (medals_frame["code_athlete"].astype(str) == str(athlete_code))
        & medals_frame["is_medallist"].fillna(False)
    ]
    medals_frame = apply_filters(
        medals_frame, nocs=nocs, sports=sports, medals=medals
    )
    if medals_frame.empty:
        medals_html = "<p>No medals matching the selected filters.</p>"
    else:
        medal_order = {"Gold": 0, "Silver": 1, "Bronze": 2}
        medals_frame = medals_frame.assign(
            _order=medals_frame["medal_type"].map(medal_order).fillna(3)
        ).sort_values(["_order", "medal_date", "discipline", "event"])
        medal_items = []
        for row in medals_frame.itertuples(index=False):
            medal_type = escape(_display_value(row.medal_type))
            discipline = escape(_display_value(row.discipline))
            event = escape(_display_value(row.event))
            medal_items.append(
                f"<li><strong>{medal_type}</strong> - {discipline}: {event}</li>"
            )
        medals_html = f"<ul>{''.join(medal_items)}</ul>"

    return (
        "<article class='athlete-card' style='font-family: sans-serif; "
        "border: 1px solid #dbe2ea; border-radius: 12px; padding: 18px; "
        "max-width: 760px;'>"
        "<div style='display:flex; align-items:center; gap:16px; margin-bottom:16px;'>"
        "<svg role='img' aria-label='Generated initials avatar' width='76' height='76' "
        "viewBox='0 0 76 76' xmlns='http://www.w3.org/2000/svg'>"
        "<circle cx='38' cy='38' r='37' fill='#dbeafe'/>"
        "<text x='38' y='46' text-anchor='middle' font-size='25' font-weight='700' "
        "font-family='sans-serif' fill='#1d4ed8'>"
        f"{initials}</text></svg>"
        f"<div><h3 style='margin:0'>{escape(name)}</h3>"
        f"<p style='margin:6px 0 0'>{escape(country_label)}</p></div></div>"
        f"<dl style='display:grid; grid-template-columns:repeat(auto-fit, "
        f"minmax(190px, 1fr)); gap:12px; margin:0'>{detail_html}</dl>"
        f"<section><h4>Medals</h4>{medals_html}</section></article>"
    )


def build_age_figure(
    athletes: pd.DataFrame, split_by_gender: bool = True
) -> go.Figure:
    eligible = athletes.dropna(subset=["age"])
    if eligible.empty:
        figure = go.Figure()
        figure.add_annotation(
            text="No athlete ages match the selected filters.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
        return figure

    if split_by_gender:
        figure = px.violin(
            eligible,
            x="gender",
            y="age",
            color="gender",
            box=True,
            points="outliers",
            title="Athlete age distribution by gender",
            labels={"age": "Age on 2024-07-26", "gender": "Gender"},
        )
    else:
        figure = px.violin(
            eligible,
            y="age",
            box=True,
            points="outliers",
            title="Athlete age distribution",
            labels={"age": "Age on 2024-07-26"},
        )
    figure.update_layout(showlegend=split_by_gender)
    return figure


def build_gender_figure(athletes: pd.DataFrame) -> go.Figure:
    counts = (
        athletes["gender"]
        .dropna()
        .value_counts()
        .rename_axis("Gender")
        .reset_index(name="Athletes")
    )
    if counts.empty:
        figure = go.Figure()
        figure.add_annotation(
            text="No gender records match the selected filters.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
        return figure
    figure = px.pie(
        counts,
        names="Gender",
        values="Athletes",
        hole=0.5,
        title="Gender distribution",
    )
    figure.update_traces(textposition="inside", textinfo="label+percent")
    return figure


def _athlete_choices(
    data: dict[str, pd.DataFrame],
    nocs: list[str] | None,
    sports: list[str] | None,
) -> tuple[list[tuple[str, str]], set[str]]:
    athletes = apply_filters(data["athletes"], nocs=nocs, sports=sports)
    athletes = athletes.sort_values("name_tv", na_position="last")
    choices: list[tuple[str, str]] = []
    for row in athletes.itertuples(index=False):
        code = str(row.code)
        name = _display_value(row.name_tv)
        if name == "N/A":
            name = _display_value(row.name)
        country = _display_value(row.country_code)
        disciplines = (
            ", ".join(row.disciplines)
            if isinstance(row.disciplines, (list, tuple)) and row.disciplines
            else "N/A"
        )
        choices.append(
            (f"{name} | {country} | {disciplines}", code)
        )
    return choices, {value for _, value in choices}


def build(
    data: dict[str, pd.DataFrame],
    noc_filter: gr.Component,
    sport_filter: gr.Component,
    medal_filter: gr.Component,
) -> None:
    """Create the Athlete Profiles tab and bind it to global filters."""
    choices, _ = _athlete_choices(data, None, None)
    initial_athletes = prepare_athlete_demographics(
        data, None, None, ["Gold", "Silver", "Bronze"]
    )
    with gr.Column():
        athlete_search = gr.Dropdown(
            choices=choices,
            label="Search athlete by name",
            value=None,
            filterable=True,
            allow_custom_value=False,
        )
        profile_card = gr.HTML(
            value=build_profile_card(data, None),
            label="Athlete profile",
        )
        with gr.Row():
            split_gender = gr.Checkbox(
                label="Split age distribution by gender",
                value=True,
            )
        with gr.Row():
            age_plot = gr.Plot(
                value=build_age_figure(initial_athletes),
                label="Age distribution",
            )
            gender_plot = gr.Plot(
                value=build_gender_figure(initial_athletes),
                label="Gender distribution",
            )

    def update_global_filters(
        nocs: list[str] | None,
        sports: list[str] | None,
        medals: list[str] | None,
        selected_code: str | None,
        split: bool,
    ) -> tuple[dict[str, Any], str, go.Figure, go.Figure]:
        current_choices, valid_codes = _athlete_choices(data, nocs, sports)
        selected = selected_code if selected_code in valid_codes else None
        filtered_athletes = prepare_athlete_demographics(
            data, nocs, sports, medals
        )
        return (
            gr.update(choices=current_choices, value=selected),
            build_profile_card(data, selected, medals, nocs, sports),
            build_age_figure(filtered_athletes, split),
            build_gender_figure(filtered_athletes),
        )

    def update_profile(
        athlete_code: str | None,
        nocs: list[str] | None,
        sports: list[str] | None,
        medals: list[str] | None,
    ) -> str:
        return build_profile_card(data, athlete_code, medals, nocs, sports)

    def update_demographics(
        nocs: list[str] | None,
        sports: list[str] | None,
        medals: list[str] | None,
        split: bool,
    ) -> tuple[go.Figure, go.Figure]:
        filtered_athletes = prepare_athlete_demographics(
            data, nocs, sports, medals
        )
        return (
            build_age_figure(filtered_athletes, split),
            build_gender_figure(filtered_athletes),
        )

    for filter_component in (noc_filter, sport_filter, medal_filter):
        filter_component.change(
            update_global_filters,
            inputs=[
                noc_filter,
                sport_filter,
                medal_filter,
                athlete_search,
                split_gender,
            ],
            outputs=[athlete_search, profile_card, age_plot, gender_plot],
        )

    athlete_search.change(
        update_profile,
        inputs=[athlete_search, noc_filter, sport_filter, medal_filter],
        outputs=[profile_card],
    )
    split_gender.change(
        update_demographics,
        inputs=[noc_filter, sport_filter, medal_filter, split_gender],
        outputs=[age_plot, gender_plot],
    )
