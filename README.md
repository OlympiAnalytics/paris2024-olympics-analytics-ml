# SEDS 2026 Team Project

Paris 2024 Olympic analytics dashboard built with Gradio and Plotly.

## Run locally

From this directory, install the pinned dependencies and start the app:

```bash
python -m pip install -r requirements.txt
python app.py
```

Gradio prints the local URL when the server starts.

## Data notes

The loader uses the athlete, medallist, official country medal totals, event,
schedule, NOC, and venue CSVs in `data/`. The curated NOC-to-continent lookup also
contains ISO alpha-3 codes for mapping countries. Sport-filtered country medal
counts use the event-level `medals.csv` records because the official country totals
do not include sport breakdowns.

The event-level table contains one Indonesian bronze medal that is absent from
`medals_total.csv`; all-sport country charts use `medals_total.csv` as requested.
The events/schedules join also leaves 10 schedule rows without event metadata
(ceremonies and artistic gymnastics qualification summaries); those rows are kept.

Venue coordinates are curated from the Paris 2024 competition-site GeoJSON
published through [data.gouv.fr](https://www.data.gouv.fr/datasets/paris-2024-sites-de-competition)
by the French Ministry of Sports. Low-confidence entries are flagged in
`data/venue_coords.csv` for verification.
