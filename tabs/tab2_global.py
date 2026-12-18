"""Global medal comparisons and country hierarchy."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import gradio as gr

from filters import apply_filters, filtered_country_medals


MEDAL_COLUMNS = ("Gold Medal", "Silver Medal", "Bronze Medal")


def _empty_figure(message: str) -> go.Figure:
    figure = go.Figure()
    figure.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
    )
    return figure


def _global_figures(
    data: dict[str, pd.DataFrame],
    nocs: list[str] | None,
    sports: list[str] | None,
    medals: list[str] | None,
) -> tuple[go.Figure, go.Figure, go.Figure]:
    country_medals = filtered_country_medals(
        data["medals_total"], data["medals"], nocs, sports, medals
    )
    geography = data["nocs"][["code", "continent", "iso_alpha"]].rename(
        columns={"code": "country_code"}
    )
    country_medals = country_medals.merge(
        geography, on="country_code", how="left", validate="many_to_one"
    )
    map_data = country_medals[
        country_medals["iso_alpha"].notna() & (country_medals["Total"] > 0)
    ]
    if map_data.empty:
        choropleth = _empty_figure("No mapped medal countries match these filters.")
    else:
        choropleth = px.choropleth(
            map_data,
            locations="iso_alpha",
            locationmode="ISO-3",
            color="Total",
            hover_name="country",
            hover_data={
                "country_code": True,
                "Gold Medal": True,
                "Silver Medal": True,
                "Bronze Medal": True,
                "Total": False,
                "iso_alpha": False,
                "continent": True,
            },
            color_continuous_scale="YlOrRd",
            title="Medals by country (AIN and EOR have no geographic boundary)",
            labels={"Total": "Medals", "continent": "Continent"},
        )
        choropleth.update_geos(
            showcountries=True,
            showframe=False,
            showcoastlines=True,
            projection_type="natural earth",
        )
        choropleth.update_layout(margin={"l": 0, "r": 0, "t": 45, "b": 0})

    event_medals = apply_filters(
        data["medals"], nocs=nocs, sports=sports, medals=medals
    )
    event_medals = event_medals.merge(
        geography,
        on="country_code",
        how="left",
        validate="many_to_one",
    )
    hierarchy_data = (
        event_medals.groupby(
            ["continent", "country", "discipline"], dropna=False
        )
        .size()
        .reset_index(name="medal_count")
    )
    hierarchy_data = hierarchy_data[hierarchy_data["medal_count"] > 0]
    if hierarchy_data.empty:
        hierarchy = _empty_figure("No medal hierarchy matches these filters.")
    else:
        hierarchy = px.sunburst(
            hierarchy_data,
            path=["continent", "country", "discipline"],
            values="medal_count",
            color="continent",
            title="Medals by continent, country, and sport",
        )
        hierarchy.update_layout(margin={"l": 0, "r": 0, "t": 45, "b": 0})

    top_countries = country_medals[country_medals["Total"] > 0].nlargest(
        10, "Total"
    )
    if top_countries.empty:
        comparison = _empty_figure("No medal comparisons match these filters.")
    else:
        comparison_data = top_countries.melt(
            id_vars=["country", "country_code"],
            value_vars=list(MEDAL_COLUMNS),
            var_name="Medal type",
            value_name="Medals",
        )
        comparison = px.bar(
            comparison_data,
            x="country",
            y="Medals",
            color="Medal type",
            barmode="group",
            hover_data={"country_code": True},
            title="Gold, silver, and bronze by country",
            color_discrete_map={
                "Gold Medal": "#d4a017",
                "Silver Medal": "#9ca3af",
                "Bronze Medal": "#b87333",
            },
        )
        comparison.update_layout(
            xaxis_title="Country",
            yaxis_title="Medals",
            legend_title_text="",
        )

    return choropleth, hierarchy, comparison


def build(
    data: dict[str, pd.DataFrame],
    noc_filter: gr.Component,
    sport_filter: gr.Component,
    medal_filter: gr.Component,
) -> None:
    """Create the Global Analysis tab and bind it to shared global filters."""
    initial = _global_figures(data, None, None, ["Gold", "Silver", "Bronze"])
    with gr.Column():
        choropleth_plot = gr.Plot(value=initial[0], label="Medals by country")
        hierarchy_plot = gr.Plot(value=initial[1], label="Medal hierarchy")
        comparison_plot = gr.Plot(
            value=initial[2], label="Medal comparison by country"
        )

    def update(
        nocs: list[str] | None, sports: list[str] | None, medals: list[str] | None
    ) -> tuple[go.Figure, go.Figure, go.Figure]:
        return _global_figures(data, nocs, sports, medals)

    for filter_component in (noc_filter, sport_filter, medal_filter):
        filter_component.change(
            update,
            inputs=[noc_filter, sport_filter, medal_filter],
            outputs=[choropleth_plot, hierarchy_plot, comparison_plot],
        )
