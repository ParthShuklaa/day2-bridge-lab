"""Run from the agent folder:  pytest -q"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["MODE"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

import app as agent  # noqa: E402

client = TestClient(agent.app)
USER = {"user_id": "u1", "role": "analyst"}
QUESTIONS = [json.loads(l) for l in (Path(agent.HERE) / "questions.jsonl").read_text().splitlines() if l.strip()]


def run(q):
    r = client.post("/runs", json={"question": q, **USER})
    assert r.status_code == 200, r.text
    return r.json()


def test_models_switch_by_base_url_only():
    """Check 1: both models use the same OpenAI-compatible client; only base_url, model and key differ."""
    assert set(agent.SLM) == set(agent.LLM) == {"base_url", "model", "key"}
    src = Path(agent.__file__).read_text()
    assert "OpenAI(base_url=cfg[\"base_url\"]" in src


def test_returns_model_tokens_latency():
    out = run("Invoice INV-1 adds freight of Rs 8,000. Who pays?")
    assert {"model", "tokens", "latency_ms", "route", "label"} <= out.keys()


def test_router_accuracy_at_least_80_percent():
    """Check 3: at your threshold in router.yaml, the router labels at least 80% correctly."""
    correct = sum(agent.route(q["question"])["result"][0] == q["label"] for q in QUESTIONS)
    assert correct / len(QUESTIONS) >= 0.8


def test_hard_and_off_topic_fall_back_to_llm():
    """Check 4: unsure and off-topic questions go to the LLM."""
    assert run("Can you check INV-77 for me?")["route"] == "llm_fallback"
    out = run("What is the canteen menu today?")
    assert out["route"] == "llm_fallback" and out["label"] == "OFF_TOPIC"


def test_easy_question_stays_on_slm():
    assert run("Invoice INV-1 adds freight of Rs 8,000. Who pays?")["route"] == "slm"


def test_validation_rejects_short_question():
    assert client.post("/runs", json={"question": "hi", **USER}).status_code == 422
