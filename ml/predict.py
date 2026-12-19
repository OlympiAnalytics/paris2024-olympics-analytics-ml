"""Inference for the AI tab: sport recommendation + "Olympic twins".

    from ml.predict import recommend
    result = recommend(height_cm=182, age=24, gender="Male")

result = {
    "top_sports":  [("Judo", 0.31), ("Wrestling", 0.22), ("Boxing", 0.12)],
    "twins":       DataFrame[name, country, discipline, height_cm, age, distance],
    "explanation": DataFrame[sport, feature, your_value, sport_average],
}

demo_response() returns the same structure with fake data, so the UI can be
built before the real model exists.

NOTE: weight is not an input, because the dataset has weight for only ~300
athletes (all rugby sevens).
"""
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "sport_model.joblib"
NUMERIC = ["height_cm", "age"]
LABELS = {"height_cm": "Height (cm)", "age": "Age"}


@lru_cache(maxsize=1)
def _load():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Model not found at {MODEL_PATH}. Run: python training/train.py"
        )
    return joblib.load(MODEL_PATH)


def recommend(height_cm, age, gender, top_k=3, n_twins=3):
    bundle = _load()
    model, athletes = bundle["model"], bundle["athletes"]

    is_male = int(str(gender).strip().lower() in ("male", "m"))
    x = pd.DataFrame([[height_cm, age, is_male]], columns=bundle["features"])

    # 1) Top-k sports with confidence scores
    proba = model.predict_proba(x)[0]
    order = np.argsort(proba)[::-1][:top_k]
    top_sports = [(str(model.classes_[i]), float(proba[i])) for i in order]
    sports = [s for s, _ in top_sports]

    # 2) Olympic twins: closest athletes of the same gender, in the top sports
    same_gender = athletes[athletes["is_male"] == is_male]
    pool = same_gender[same_gender["sport"].isin(sports)].copy()
    scale = athletes[NUMERIC].std()
    diff = (pool[NUMERIC] - np.array([height_cm, age])) / scale
    pool["distance"] = np.sqrt((diff ** 2).sum(axis=1)).round(2)
    twins = (
        pool.nsmallest(n_twins, "distance")
        [["name", "country", "sport"] + NUMERIC + ["distance"]]
        .rename(columns={"sport": "discipline"})
        .reset_index(drop=True)
    )
    twins["age"] = twins["age"].round(0).astype(int)
    twins["height_cm"] = twins["height_cm"].round(0)

    # 3) Explanation: you vs. the average athlete (same gender) of each sport
    rows = []
    for sport in sports:
        sub = same_gender[same_gender["sport"] == sport]
        for feat, value in zip(NUMERIC, [height_cm, age]):
            rows.append({
                "sport": sport,
                "feature": LABELS[feat],
                "your_value": round(float(value), 1),
                "sport_average": round(float(sub[feat].mean()), 1),
            })
    explanation = pd.DataFrame(rows)

    return {"top_sports": top_sports, "twins": twins, "explanation": explanation}


def demo_response():
    """Fake output in the exact format of recommend(), for building the UI."""
    top_sports = [("Judo", 0.31), ("Wrestling", 0.22), ("Boxing", 0.12)]
    twins = pd.DataFrame({
        "name": ["DOE John", "SMITH Alex", "MARTIN Luc"],
        "country": ["France", "Brazil", "Japan"],
        "discipline": ["Judo", "Wrestling", "Judo"],
        "height_cm": [182.0, 180.0, 184.0],
        "age": [24, 26, 23],
        "distance": [0.12, 0.20, 0.31],
    })
    explanation = pd.DataFrame([
        {"sport": "Judo", "feature": "Height (cm)", "your_value": 182.0, "sport_average": 180.4},
        {"sport": "Judo", "feature": "Age", "your_value": 24.0, "sport_average": 27.0},
    ])
    return {"top_sports": top_sports, "twins": twins, "explanation": explanation}


if __name__ == "__main__":
    out = recommend(height_cm=182, age=24, gender="Male")
    print(out["top_sports"])
    print(out["twins"])
    print(out["explanation"])
