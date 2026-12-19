---
title: Paris 2024 Olympics Analytics & ML
emoji: 🏅
colorFrom: yellow
colorTo: blue
sdk: gradio
sdk_version: 6.33.1
python_version: 3.12
app_file: app.py
pinned: false
---

# Paris 2024 Olympics Analytics and ML

## Project overview

An interactive Gradio dashboard for exploring Paris 2024 Olympic athletes, medals, events, schedules, and venues through shared filters, visual summaries, athlete profiles, and a competition timeline and map.

## Links

- Live demo: TODO — add the Hugging Face Space URL.
- GitHub repository: TODO — add the GitHub repository URL.
- Weights & Biases project: TODO — add the W&B project URL.

## Features

- Global filters: country (NOC), sport, and medal type filters shared across the analytics tabs.
- Tab 1 — Overview: participation and medal KPIs, medal distribution, and official country standings.
- Tab 2 — Global Analysis: country medal maps and comparisons by continent, country, and sport.
- Tab 3 — Athlete Profiles: searchable athlete profiles and filtered age and gender summaries.
- Tab 4 — Competition Arena: event schedule timeline and venue map with location-confidence markers.
- ML tab: placeholder for the teammate's final model, inference contract, and production-ready interface; the current implementation is provisional.
- W&B monitoring: placeholder for the teammate to finalize experiment and inference monitoring configuration; do not treat the current integration as production-ready.

## Dataset

The source dataset is [Paris 2024 Olympic Summer Games on Kaggle](https://www.kaggle.com/datasets/piterfm/paris-2024-olympic-summer-games), published by `piterfm`. The dashboard loads these files:

- `athletes.csv`
- `events.csv`
- `medallists.csv`
- `medals.csv`
- `medals_total.csv`
- `nocs.csv`
- `schedules.csv`
- `venues.csv`
- `noc_continent.csv` (curated NOC-to-continent mapping)
- `venue_coords.csv` (curated venue coordinates and confidence labels)

The loader removes duplicate rows, parses serialized list and boolean values, normalizes medal labels and NOC codes, converts numeric and date fields, computes athlete age as of the Paris 2024 opening date, and joins event metadata, continent mappings, and venue coordinates.

Known data caveats:

- Height and weight are missing for many athletes; unavailable or zero measurements are treated as missing.
- The event-level medal table includes one Indonesian bronze medal absent from the official country totals in `medals_total.csv`.
- Some venue coordinates and NOC continent assignments are low-confidence and are marked in their curated files.
- The source does not provide athlete images, so profiles use generated initials avatars.
- The source does not link athletes to specific venues; venue locations cannot be filtered by athlete participation, country, or medal.
- The schedule is not a full athlete participation schedule. Country and medal filters match events with medal records; unmatched schedule rows may remain.

## Project structure

```text
.
├── app.py
├── data.py
├── filters.py
├── requirements.txt
├── requirements-dev.txt
├── DEPLOY.md
├── scripts/
│   └── deploy_space.ps1
├── data/
│   ├── athletes.csv
│   ├── coaches.csv                # not loaded
│   ├── events.csv
│   ├── medallists.csv
│   ├── medals.csv
│   ├── medals_total.csv
│   ├── nocs.csv
│   ├── noc_continent.csv
│   ├── schedules.csv
│   ├── schedules_preliminary.csv  # not loaded
│   ├── teams.csv                  # not loaded
│   ├── technical_officials.csv    # not loaded
│   ├── torch_route.csv            # not loaded
│   ├── venue_coords.csv
│   ├── venues.csv
│   └── results/                   # 45 files; not loaded or sent to the Space
├── tabs/                        # Tabs 1–5
├── ml/                          # Provisional model inference
├── inference/                   # Provisional inference/W&B integration
├── models/                      # Current provisional model artifact
├── training/                    # Model training code
├── tests/
├── notebooks/
└── SEDS_2026_Team_Project.ipynb
```

## Run locally

The Hugging Face Space supplies Gradio 6.33.1 through `sdk_version`. For a local install, install that same Gradio version explicitly:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install gradio==6.33.1 -r requirements.txt
python app.py
```

Install the test dependency and run the test suite with:

```powershell
python -m pip install -r requirements-dev.txt
$env:GRADIO_ANALYTICS_ENABLED = "False"
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
$env:JOBLIB_MULTIPROCESSING = "0"
$env:LOKY_MAX_CPU_COUNT = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
python -m pytest
```

## Deploy on Hugging Face Spaces

Create a Gradio Space, then follow the staging and push instructions in [DEPLOY.md](DEPLOY.md). The deployment helper copies only the app's runtime files and the 10 CSVs it loads; it excludes `data/results/`, unused source CSVs, tests, notebooks, and training code.

If the W&B integration is enabled, add `WANDB_API_KEY` under the Space's **Settings → Variables and secrets → Secrets**. Never put the key in this repository or in the README. The W&B integration is provisional and may not be needed until the teammate completes it.

## ML model

TODO (teammate): replace or validate the provisional model artifact, confirm the model input/output contract, document evaluation results and limitations, and finalize CPU inference behavior for the Space.

## MLOps and W&B

TODO (teammate): finalize the W&B project/entity, define which inference metrics and feedback are collected, validate behavior when `WANDB_API_KEY` is absent, and document the monitoring workflow. Store credentials as Space secrets only.

## Team and contributions

- [Your name] — dataset preparation, shared filters, and Tabs 1–4.
- [Teammate name] — TODO: ML model, ML tab, and W&B/MLOps integration.
- [Other contributor name] — TODO: add role and contributions.

## Credits and license

The underlying Olympic dataset is credited to `piterfm` and is available from the [Kaggle dataset page](https://www.kaggle.com/datasets/piterfm/paris-2024-olympic-summer-games). Review the dataset's current Kaggle license and terms before redistributing its files, and comply with any attribution or usage requirements. The curated continent mapping and venue coordinates are project-maintained files; venue coordinates were curated from the Paris 2024 competition-site data published on [data.gouv.fr](https://www.data.gouv.fr/datasets/paris-2024-sites-de-competition).
