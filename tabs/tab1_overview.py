"""Overview KPIs and medal charts."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import gradio as gr

from filters import apply_filters, filtered_country_medals


MEDAL_COLUMNS = ("Gold Medal", "Silver Medal", "Bronze Medal")
MEDAL_LABELS = ("Gold", "Silver", "Bronze")


def _dashboard_values(
    data: dict[str, pd.DataFrame],
    nocs: list[str] | None,
    sports: list[str] | None,
    medals: list[str] | None,
) -> tuple[list[int], go.Figure, go.Figure]:
    athletes = apply_filters(data["athletes"], nocs=nocs, sports=sports)
    medallists = apply_filters(
        data["medallists"], nocs=nocs, sports=sports, medals=medals
    )
    medallists = medallists[medallists["is_medallist"].fillna(False)]
    country_medals = filtered_country_medals(
        data["medals_total"], data["medals"], nocs, sports, medals
    )

    medal_counts = [
        int(country_medals[column].sum()) for column in MEDAL_COLUMNS
    ]
    sports_count = int(medallists["discipline"].nunique())
    events_count = int(
        medallists[["discipline", "event"]].drop_duplicates().shape[0]
    )
    metrics = [
        int(athletes["code"].nunique()),
        int(country_medals.loc[country_medals["Total"] > 0, "country_code"].nunique()),
        sports_count,
        int(country_medals["Total"].sum()),
        events_count,
    ]

    donut = px.pie(
        names=MEDAL_LABELS,
        values=medal_counts,
        hole=0.56,
        title="Medal distribution",
        color_discrete_map={
            "Gold": "#d4a017",
            "Silver": "#9ca3af",
            "Bronze": "#b87333",
        },
    )
    donut.update_traces(textposition="inside", textinfo="label+percent")

    top_ten = country_medals[country_medals["Total"] > 0].nlargest(10, "Total")
    if top_ten.empty:
        standings = go.Figure()
        standings.add_annotation(
            text="No medal standings match the selected filters.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
    else:
        standings = px.bar(
            top_ten.sort_values("Total"),
            x="Total",
            y="country",
            orientation="h",
            color="Total",
            text="Total",
            hover_data={
                "country_code": True,
                "Gold Medal": True,
                "Silver Medal": True,
                "Bronze Medal": True,
                "Total": False,
            },
            title="Top 10 medal standings",
            labels={"country": "Country", "Total": "Medals"},
            color_continuous_scale="YlOrRd",
        )
        standings.update_traces(textposition="outside")
    standings.update_layout(showlegend=False)

    return metrics, donut, standings


def build(
    data: dict[str, pd.DataFrame],
    noc_filter: gr.Component,
    sport_filter: gr.Component,
    medal_filter: gr.Component,
) -> None:
    """Create the Overview tab and bind it to the shared global filters."""
    initial_metrics, initial_donut, initial_standings = _dashboard_values(
        data, None, None, list(MEDAL_LABELS)
    )

    with gr.Column():
        with gr.Row():
            athletes_kpi = gr.Number(
                label="Athletes", value=initial_metrics[0], precision=0
            )
            countries_kpi = gr.Number(
                label="Countries with medals",
                value=initial_metrics[1],
                precision=0,
            )
            sports_kpi = gr.Number(
                label="Sports", value=initial_metrics[2], precision=0
            )
            medals_kpi = gr.Number(
                label="Medals", value=initial_metrics[3], precision=0
            )
            events_kpi = gr.Number(
                label="Events", value=initial_metrics[4], precision=0
            )
        with gr.Row():
            medal_donut = gr.Plot(value=initial_donut, label="Medal distribution")
            standings_plot = gr.Plot(
                value=initial_standings, label="Top 10 medal standings"
            )

    def update(
        nocs: list[str] | None, sports: list[str] | None, medals: list[str] | None
    ) -> tuple[int, int, int, int, int, go.Figure, go.Figure]:
        metrics, donut, standings = _dashboard_values(data, nocs, sports, medals)
        return (*metrics, donut, standings)

    for filter_component in (noc_filter, sport_filter, medal_filter):
        filter_component.change(
            update,
            inputs=[noc_filter, sport_filter, medal_filter],
            outputs=[
                athletes_kpi,
                countries_kpi,
                sports_kpi,
                medals_kpi,
                events_kpi,
                medal_donut,
                standings_plot,
            ],
        )
