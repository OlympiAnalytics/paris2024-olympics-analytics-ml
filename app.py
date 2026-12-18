"""Gradio application entry point for the analytics dashboard."""

import gradio as gr

from data import load_data
from tabs import tab1_overview, tab2_global


def build_app() -> gr.Blocks:
    data = load_data()
    participant_codes = set(data["athletes"]["country_code"].dropna().astype(str))
    noc_options = (
        data["nocs"][data["nocs"]["code"].isin(participant_codes)]
        .sort_values("country")
    )
    countries = [
        (f"{row.country} ({row.code})", row.code)
        for row in noc_options.itertuples(index=False)
    ]
    sports = sorted(data["events"]["sport"].dropna().astype(str).unique())

    with gr.Blocks(title="Paris 2024 Olympics Analytics") as demo:
        gr.Markdown("# Paris 2024 Olympics: Analytics Dashboard")
        gr.Markdown(
            "Explore athlete and medal data. Filters apply across the available tabs."
        )
        gr.Markdown(
            "Data note: the event medal table lists one Indonesian bronze medal "
            "that is absent from the official country totals."
        )
        with gr.Row():
            noc_filter = gr.Dropdown(
                choices=countries,
                label="Country (NOC)",
                multiselect=True,
                value=None,
                scale=2,
            )
            sport_filter = gr.Dropdown(
                choices=sports,
                label="Sport",
                multiselect=True,
                value=None,
                scale=2,
            )
            medal_filter = gr.CheckboxGroup(
                choices=["Gold", "Silver", "Bronze"],
                label="Medal Type",
                value=["Gold", "Silver", "Bronze"],
                scale=2,
            )

        with gr.Tabs():
            with gr.Tab("Overview"):
                tab1_overview.build(data, noc_filter, sport_filter, medal_filter)
            with gr.Tab("Global Analysis"):
                tab2_global.build(data, noc_filter, sport_filter, medal_filter)
            with gr.Tab("Athlete Profiles"):
                gr.Markdown(
                    "Tab 3 placeholder - athlete profiles and performance analytics "
                    "will be added separately."
                )
            with gr.Tab("Competition Arena"):
                gr.Markdown(
                    "Tab 4 placeholder - event timelines and venue mapping will be "
                    "added separately."
                )
            with gr.Tab("Machine Learning"):
                gr.Markdown(
                    "ML tab placeholder - reserved for the teammate's model and W&B "
                    "integration."
                )

    return demo


if __name__ == "__main__":
    build_app().launch()
