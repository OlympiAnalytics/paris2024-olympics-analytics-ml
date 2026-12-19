import os

MODEL_PATH = os.getenv("MODEL_PATH", "models/model.joblib")
ATHLETES_CSV = os.getenv("ATHLETES_CSV", "data/athletes.csv")

WANDB_PROJECT = os.getenv("WANDB_PROJECT", "paris2024-olympics")
WANDB_ENTITY = os.getenv("WANDB_ENTITY") or None

# Model contract (shared with Yakout)
NUMERIC = ["height_cm", "weight_kg", "age"]
CATEGORICAL = ["gender"]
FEATURES = NUMERIC + CATEGORICAL
GENDERS = ["Male", "Female"]

# Mapping: our name -> column name in data/athletes.csv
COLS = {
    "name": "name",
    "gender": "gender",
    "country": "country",
    "height": "height",
    "weight": "weight",
    "disciplines": "disciplines",
    "birth_date": "birth_date",
}

REFERENCE_DATE = "2024-07-26"      # opening ceremony, used to compute age
MIN_ATHLETES_PER_SPORT = 30        # ignore tiny sports (too few examples to learn)