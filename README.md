# SEDS 2026 Team Project

Paris 2024 Olympic analytics dashboard built with Gradio and Plotly.

## Features

- **Overview:** filter-aware athlete, country, sport, medal, and event KPIs; medal
  distribution; Top 10 official medal standings.
- **Global Analysis:** medal choropleth, continent/country/sport hierarchy, and
  country medal comparison.
- **Athlete Profiles:** searchable athlete cards with generated initials avatars,
  medal records, age distribution, and gender distribution.
- **Competition Arena:** filterable event timeline and venue map with coordinate
  confidence markers. The timeline displays up to 150 rows at once and prioritizes
  medal events when capped. Rows without source end times are displayed as one-minute
  markers; unmatched event metadata is retained where possible.
- **Machine Learning:** placeholder reserved for the teammate's model and W&B work.

Country, sport, and medal-type filters are shared across the analytics tabs. On the
Arena tab, country and medal filters restrict the schedule to events with matching
medal results; this is not a full athlete participation schedule. Venue locations
cannot be narrowed by country or medal because the source data has no athlete-to-venue
mapping.

## Run locally

From this directory, install the pinned dependencies and start the app:

```bash
python -m pip install -r requirements.txt
python app.py
```

Gradio prints the local URL when the server starts.

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

## Data notes and caveats

The loader uses the athlete, medallist, official country medal totals, event,
schedule, NOC, and venue CSVs in `data/`. The curated NOC-to-continent lookup also
contains ISO alpha-3 codes for mapping countries. Sport-filtered country medal
counts use the event-level `medals.csv` records because the official country totals
do not include sport breakdowns.

The event-level table contains one Indonesian bronze medal that is absent from
`medals_total.csv`; all-sport country charts use `medals_total.csv` as requested.
The events/schedules join also leaves 10 schedule rows without event metadata
(ceremonies and artistic gymnastics qualification summaries); those rows are kept.
Athlete image URLs are not available, so profile cards use generated initials avatars.

Venue coordinates are curated from the Paris 2024 competition-site GeoJSON
published through [data.gouv.fr](https://www.data.gouv.fr/datasets/paris-2024-sites-de-competition)
by the French Ministry of Sports. Low-confidence entries are flagged in
`data/venue_coords.csv` for verification and appear as red markers on the map.
