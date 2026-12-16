"""Run from day2-bridge-sample/agent:  pytest -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["MODE"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

import app as agent  # noqa: E402

client = TestClient(agent.app)
USER = {"user_id": "u1", "role": "analyst"}


def run(q):
    r = client.post("/runs", json={"question": q, **USER})
    assert r.status_code == 200, r.text
    return r.json()


def test_returns_model_tokens_latency():
    out = run("Invoice INV-1 adds freight of Rs 8,000. Who pays?")
    assert {"model", "tokens", "latency_ms", "route", "label"} <= out.keys()


def test_easy_question_stays_on_slm():
    assert run("Invoice INV-1 adds freight of Rs 8,000. Who pays?")["route"] == "slm"


def test_unsure_question_falls_back_to_llm():
    assert run("Can you check INV-77 for me?")["route"] == "llm_fallback"


def test_off_topic_is_caught_by_the_llm():
    out = run("What is the canteen menu today?")
    assert out["route"] == "llm_fallback" and out["label"] == "OFF_TOPIC"


def test_validation_rejects_short_question():
    assert client.post("/runs", json={"question": "hi", **USER}).status_code == 422
