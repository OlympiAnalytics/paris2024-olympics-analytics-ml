import os
import time
import uuid

import pandas as pd
import wandb

from inference.config import WANDB_ENTITY, WANDB_PROJECT

_run = None
_disabled = False
_rows = []


def _get_run():
    global _run, _disabled
    if _disabled:
        return None
    if _run is None:
        try:
            _run = wandb.init(
                project=WANDB_PROJECT,
                entity=WANDB_ENTITY,
                job_type="inference",
                name=f"app-{time.strftime('%Y%m%d-%H%M%S')}",
                mode=os.getenv("WANDB_MODE", "online"),
            )
        except Exception as e:
            print(f"[wandb] disabled: {e}")
            _disabled = True
    return _run


def new_query_id() -> str:
    return uuid.uuid4().hex[:8]


def log_prediction(query_id: str, inputs: dict, result: dict, latency_ms: float):
    run = _get_run()
    if run is None:
        return
    sports = result["sports"]
    row = {"query_id": query_id, **inputs,
           "top1_sport": sports[0]["sport"],
           "top1_confidence": sports[0]["confidence"],
           "top2_sport": sports[1]["sport"] if len(sports) > 1 else "",
           "top3_sport": sports[2]["sport"] if len(sports) > 2 else "",
           "neighbors": ", ".join(result["neighbors"]["name"]),
           "latency_ms": latency_ms}
    _rows.append(row)
    wandb.log({
        "top1_confidence": sports[0]["confidence"],
        "latency_ms": latency_ms,
        "input/height_cm": inputs["height_cm"],
        "input/age": inputs["age"],
        "queries": wandb.Table(dataframe=pd.DataFrame(_rows)),
    })

def log_feedback(query_id: str, value: int):
    """value: +1 (thumbs up) or -1 (thumbs down)"""
    run = _get_run()
    if run is None or not query_id:
        return
    wandb.log({"feedback": value, "feedback_query_id": query_id})