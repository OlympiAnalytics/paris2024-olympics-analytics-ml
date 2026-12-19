import time

import gradio as gr
import spaces

from inference.config import GENDERS
from inference.wandb_logger import log_feedback, log_prediction, new_query_id
from ml.predict import recommend


@spaces.GPU
def _run(height, age, gender):
    inputs = {"height_cm": height, "age": age, "gender": gender}
    t0 = time.perf_counter()
    out = recommend(height_cm=height, age=age, gender=gender)
    latency_ms = (time.perf_counter() - t0) * 1000

    result = {
        "sports": [{"sport": s, "confidence": c} for s, c in out["top_sports"]],
        "neighbors": out["twins"],
    }
    qid = new_query_id()
    log_prediction(qid, inputs, result, latency_ms)

    scores = dict(out["top_sports"])
    twins = out["twins"].rename(columns={
        "name": "Athlete", "country": "Country", "discipline": "Discipline",
        "height_cm": "Height (cm)", "age": "Age", "distance": "Distance"})
    expl = out["explanation"].rename(columns={
        "sport": "Sport", "feature": "Feature",
        "your_value": "You", "sport_average": "Sport average"})
    return scores, twins, expl, qid, "Was this recommendation useful?"


def _feedback(value, qid):
    if not qid:
        return "Make a recommendation first."
    log_feedback(qid, value)
    return "Thanks for your feedback!"


def build_ai_tab():
    gr.Markdown("## Which Olympic sport suits you?\n"
                "Enter your profile to get the 3 best-matching sports and the real "
                "Paris 2024 athletes most similar to you.")
    with gr.Row():
        with gr.Column():
            height = gr.Slider(140, 220, value=175, step=1, label="Height (cm)")
            age = gr.Slider(14, 50, value=25, step=1, label="Age")
            gender = gr.Radio(GENDERS, value=GENDERS[0], label="Gender")
            btn = gr.Button("Recommend sports", variant="primary")
        with gr.Column():
            top_sports = gr.Label(num_top_classes=3, label="Top 3 recommended sports (confidence)")
            gr.Markdown("**Most similar real athletes** (in the recommended sports)")
            twins = gr.Dataframe(interactive=False)
            gr.Markdown("**Why these sports?** You compared with the average athlete of each sport")
            expl = gr.Dataframe(interactive=False)
            fb_prompt = gr.Markdown()
            with gr.Row():
                up = gr.Button("👍")
                down = gr.Button("👎")
            fb_status = gr.Markdown()

    qid = gr.State("")
    btn.click(_run, [height, age, gender], [top_sports, twins, expl, qid, fb_prompt])
    up.click(lambda q: _feedback(1, q), qid, fb_status)
    down.click(lambda q: _feedback(-1, q), qid, fb_status)