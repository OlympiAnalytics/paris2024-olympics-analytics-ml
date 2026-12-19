"""Train a sport-recommendation model on the Paris 2024 athletes and track it with W&B.

Given an athlete's height, age and gender, the model predicts the probability
of each sport, so the app can show the top-3.

Notes
- Weight is NOT used: athletes.csv has weight for only ~300 athletes (rugby).
- "Athletics" is split into event groups (Sprints, Throws, Jumps, ...) using
  the `events` column, because one big mixed "Athletics" class is hard to learn
  from height alone. Disable with --no-split-athletics.

Usage (from the project root):
    wandb login                      # once
    python training/train.py
    python training/train.py --class-weight balanced_subsample
    python training/train.py --no-split-athletics
    python training/train.py --offline   # no internet / no W&B login
"""
import argparse
import ast
import re
from pathlib import Path

import joblib
import pandas as pd
import wandb
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, top_k_accuracy_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "athletes.csv"
MODEL_DIR = ROOT / "models"
MODEL_PATH = MODEL_DIR / "sport_model.joblib"
GAMES_START = pd.Timestamp("2024-07-26")
FEATURES = ["height_cm", "age", "is_male"]


def parse_list(value):
    """'["Wrestling"]' (string) -> ['Wrestling']."""
    try:
        items = ast.literal_eval(value)
        return items if isinstance(items, list) else []
    except (ValueError, SyntaxError):
        return []


def athletics_group(event):
    """Map an athletics event name to a group, e.g. "Men's Shot Put" -> Throws."""
    e = str(event).lower()
    if "walk" in e:
        return "Athletics - Race Walk"
    if "marathon" in e:
        return "Athletics - Marathon"
    if "decathlon" in e or "heptathlon" in e:
        return "Athletics - Combined"
    if any(k in e for k in ("shot", "discus", "hammer", "javelin")):
        return "Athletics - Throws"
    if "jump" in e or "vault" in e:
        return "Athletics - Jumps"
    if "hurdles" in e:
        return "Athletics - Hurdles"
    if re.search(r"\b(100|200|400)m", e) or "relay" in e:
        return "Athletics - Sprints"
    return "Athletics - Distance"


def refine_sport(discipline, events, split_athletics):
    if split_athletics and discipline == "Athletics" and events:
        return athletics_group(events[0])
    return discipline


def load_data(min_athletes, split_athletics):
    df = pd.read_csv(DATA_PATH)
    df = df[df["function"] == "Athlete"].copy()
    n_total = len(df)

    disciplines = df["disciplines"].apply(parse_list)
    events = df["events"].apply(parse_list)
    df["sport"] = [
        refine_sport(d[0] if d else None, ev, split_athletics)
        for d, ev in zip(disciplines, events)
    ]

    # Height equal to 0 means "missing" in this dataset.
    height = pd.to_numeric(df["height"], errors="coerce").where(lambda s: s > 0)
    height = height.where(height >= 3, height * 100)  # metres -> cm if needed
    birth = pd.to_datetime(df["birth_date"], errors="coerce")

    df["height_cm"] = height
    df["age"] = (GAMES_START - birth).dt.days / 365.25
    df["is_male"] = (df["gender"] == "Male").astype(int)

    df = df.dropna(subset=["sport", "height_cm", "age"])
    df = df[df["height_cm"].between(120, 230) & df["age"].between(12, 70)]
    n_complete = len(df)

    # Drop very rare sports: they cannot be learned or evaluated reliably.
    counts = df["sport"].value_counts()
    df = df[df["sport"].isin(counts[counts >= min_athletes].index)]

    print(f"Athletes: {n_total} | with usable height/age: {n_complete} "
          f"| kept after rare-sport filter: {len(df)}")
    print(f"Classes kept: {df['sport'].nunique()}")
    print(df["sport"].value_counts().head(15).to_string())
    return df, n_total, n_complete


def main():
    parser = argparse.ArgumentParser()
    # Underscore aliases let W&B sweeps pass --n_estimators=... etc.
    # Defaults = best configuration found by the W&B sweep (top-3 gain +0.175).
    parser.add_argument("--n-estimators", "--n_estimators", type=int, default=400)
    parser.add_argument("--max-depth", "--max_depth", type=int, default=6)
    parser.add_argument("--min-samples-leaf", "--min_samples_leaf", type=int, default=20)
    parser.add_argument("--min-athletes", type=int, default=20,
                        help="keep sports with at least this many athletes")
    parser.add_argument("--class-weight", default="none",
                        choices=["none", "balanced", "balanced_subsample"])
    parser.add_argument("--no-split-athletics", action="store_true")
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--project", default="paris2024-sport-recommender")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-save", "--no_save", action="store_true",
                        help="experiment only: do not overwrite models/sport_model.joblib")
    args = parser.parse_args()

    df, n_total, n_complete = load_data(args.min_athletes, not args.no_split_athletics)
    if df["sport"].nunique() < 2:
        raise SystemExit("Need at least 2 classes to train. Lower --min-athletes.")

    X, y = df[FEATURES], df["sport"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=args.test_size, stratify=y, random_state=args.seed
    )

    run = wandb.init(
        project=args.project,
        config=vars(args),
        mode="offline" if args.offline else "online",
    )
    wandb.config.update({
        "features": FEATURES,
        "n_athletes_total": n_total,
        "n_athletes_complete": n_complete,
        "n_athletes_used": len(df),
        "n_classes": int(y.nunique()),
    })

    model = RandomForestClassifier(
        n_estimators=args.n_estimators,
        max_depth=args.max_depth,
        min_samples_leaf=args.min_samples_leaf,
        class_weight=None if args.class_weight == "none" else args.class_weight,
        n_jobs=-1,
        random_state=args.seed,
    )
    model.fit(X_train, y_train)

    pred = model.predict(X_test)
    proba = model.predict_proba(X_test)
    labels = model.classes_
    n_classes = len(labels)

    # Baselines: always guess the most common class / the 3 most common classes.
    common = y_train.value_counts().index
    metrics = {
        "top1_accuracy": accuracy_score(y_test, pred),
        "balanced_accuracy": balanced_accuracy_score(y_test, pred),
        "baseline_top1": float((y_test == common[0]).mean()),
        "baseline_top3": float(y_test.isin(common[:3]).mean()),
    }
    for k in (3, 5):
        if n_classes > k:
            metrics[f"top{k}_accuracy"] = top_k_accuracy_score(
                y_test, proba, k=k, labels=labels)
    metrics["top3_gain_over_baseline"] = (
        metrics.get("top3_accuracy", 0) - metrics["baseline_top3"])
    wandb.log(metrics)
    print({k: round(v, 3) for k, v in metrics.items()})

    # Feature importances as a W&B table + bar chart.
    imp = wandb.Table(
        data=[[f, float(v)] for f, v in zip(FEATURES, model.feature_importances_)],
        columns=["feature", "importance"],
    )
    wandb.log({"feature_importance": wandb.plot.bar(
        imp, "feature", "importance", title="Feature importance")})

    # Save the model locally and as a W&B artifact (the app will load this).
    # The athlete table is stored with the model: predict.py uses it to find
    # "Olympic twins" and to compare the user to each class's average.
    if not args.no_save:
        MODEL_DIR.mkdir(exist_ok=True)
        athletes = df[["name", "country", "sport", "height_cm", "age",
                       "is_male"]].reset_index(drop=True)
        joblib.dump({"model": model, "features": FEATURES, "classes": list(labels),
                     "athletes": athletes}, MODEL_PATH, compress=3)
        artifact = wandb.Artifact("sport-recommender", type="model", metadata=metrics)
        artifact.add_file(str(MODEL_PATH))
        run.log_artifact(artifact)
        print(f"Model saved to {MODEL_PATH}")

    run.finish()


if __name__ == "__main__":
    main()
