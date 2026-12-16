"""Python agent service: POST /runs. The SLM answers first; low-confidence questions fall back to the LLM.

Run:  uvicorn app:app --port 8001 --reload
The router threshold lives in agent/router.yaml (committed, so it's part of your submission).
"""
import json
import os
import re
import time
import uuid
from pathlib import Path

import yaml
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / ".env")

MODE = os.getenv("MODE", "mock")                                    # CHANGE in .env: mock | live
SLM = {"base_url": os.getenv("SLM_BASE_URL", "http://localhost:8000/v1"),   # vLLM or Ollama
       "model": os.getenv("SLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct"), "key": os.getenv("SLM_API_KEY", "EMPTY")}
LLM = {"base_url": os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
       "model": os.getenv("LLM_MODEL", "gpt-4o-mini"), "key": os.getenv("LLM_API_KEY", "")}
# Example prices in USD per 1M tokens (in, out), used for the cost columns. Check current pricing before quoting.
PRICES = {"slm": (0.05, 0.10), "llm": (0.15, 0.60)}

LABELS = ["RATE_ABOVE_CONTRACT", "LATE_INVOICE", "FREIGHT_NOT_ALLOWED", "DUPLICATE", "OK", "OFF_TOPIC"]
SYSTEM = ("You check vendor invoices. Classify the question with one label from: " + ", ".join(LABELS) +
          '. Reply with JSON only: {"label": "...", "confidence": 0.0-1.0, "answer": "one line"}')
ANSWERS = {"RATE_ABOVE_CONTRACT": "The rate is above the contract rate; raise an exception.",
           "LATE_INVOICE": "Invoices must be raised within 30 days of delivery.",
           "FREIGHT_NOT_ALLOWED": "The vendor pays freight; reject the freight line.",
           "DUPLICATE": "Same PO and amount as an earlier invoice: put it on hold.",
           "OK": "A valid invoice is paid within 45 days.",
           "OFF_TOPIC": "I can only help with invoice checks."}


def threshold() -> float:
    """Read every time, so a change in router.yaml is picked up without restarting."""
    return float(yaml.safe_load((HERE / "router.yaml").read_text())["confidence_threshold"])


app = FastAPI(title="Day 2 agent service")


class RunRequest(BaseModel):          # Pydantic here = zod in Express
    question: str = Field(min_length=3, max_length=2000)
    user_id: str
    role: str


class RunResult(BaseModel):
    run_id: str
    label: str
    confidence: float
    answer: str
    model: str
    route: str                        # "slm" or "llm_fallback"
    tokens: dict
    latency_ms: int


# ---------------------------------------------------------------- mock models (no keys)
def _has(q, phrase):
    return re.search(r"\b" + re.escape(phrase) + r"\b", q) is not None   # whole words only


# The mock SLM knows a few cue words, with a confidence for each. It misses synonyms and makes some mistakes.
SLM_CUES = [("days after delivery", "LATE_INVOICE", 0.90), ("freight", "FREIGHT_NOT_ALLOWED", 0.92),
            ("same po", "DUPLICATE", 0.90), ("bills", "RATE_ABOVE_CONTRACT", 0.86),
            ("payment terms", "OK", 0.85), ("transport", "FREIGHT_NOT_ALLOWED", 0.80), ("paid", "OK", 0.80),
            ("bill", "RATE_ABOVE_CONTRACT", 0.78), ("charged", "RATE_ABOVE_CONTRACT", 0.70),
            ("late", "LATE_INVOICE", 0.65), ("rate", "RATE_ABOVE_CONTRACT", 0.60)]

# The mock LLM knows many more phrasings and spots off-topic requests.
LLM_RULES = [("DUPLICATE", ["same po", "identical", "twice", "duplicate"]),
             ("FREIGHT_NOT_ALLOWED", ["freight", "transport", "haulage", "delivery charge", "moving"]),
             ("LATE_INVOICE", ["days after", "late", "time limit", "reached us", "overdue"]),
             ("OK", ["payment terms", "checks out", "settle", "be paid", "correct on", "matches the contract"]),
             ("RATE_ABOVE_CONTRACT", ["rate", "price", "charged", "bills", "per metre", "unit price"])]
ON_TOPIC = r"\b(inv|invoice|invoices|vendor|po|freight|payment|rate|bill|goods|order|price)\b"


def mock_slm(question):
    q = question.lower()
    hits = [(conf, label) for cue, label, conf in SLM_CUES if _has(q, cue)]
    if not hits:
        return "OK", 0.45                         # unsure -> falls back at most thresholds
    conf, label = max(hits)
    return label, conf


def mock_llm(question):
    q = question.lower()
    if not re.search(ON_TOPIC, q):
        return "OFF_TOPIC", 0.95
    for label, phrases in LLM_RULES:
        if any(_has(q, p) for p in phrases):
            return label, 0.95
    return "OK", 0.70


def usage_for(kind, question, answer):
    t_in, t_out = (len(SYSTEM) + len(question)) // 4, max(1, len(answer) // 4)
    p_in, p_out = PRICES[kind]
    latency = (120 + 4 * t_out) if kind == "slm" else (450 + 12 * t_out)     # simulated ms
    return {"in": t_in, "out": t_out}, latency, (t_in * p_in + t_out * p_out) / 1e6


# ---------------------------------------------------------------- live models (OpenAI-compatible)
def live_call(cfg, question):
    from openai import OpenAI
    client = OpenAI(base_url=cfg["base_url"], api_key=cfg["key"] or "EMPTY")   # only base_url changes per model
    t0 = time.time()
    r = client.chat.completions.create(model=cfg["model"], temperature=0, max_tokens=120,
                                       messages=[{"role": "system", "content": SYSTEM},
                                                 {"role": "user", "content": question}])
    text = r.choices[0].message.content or ""
    try:
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        label, conf, answer = data.get("label", "OK"), float(data.get("confidence", 0.5)), data.get("answer", "")
    except Exception:
        label, conf, answer = "OK", 0.0, text[:200]          # unparseable -> confidence 0 -> fallback
    usage = {"in": r.usage.prompt_tokens, "out": r.usage.completion_tokens} if r.usage else {"in": 0, "out": 0}
    return label, conf, answer, usage, int((time.time() - t0) * 1000)


# ---------------------------------------------------------------- one model, and the router
def classify(kind, question):
    """Returns label, confidence, answer, model name, tokens, latency_ms, cost_usd for one model."""
    cfg = SLM if kind == "slm" else LLM
    if MODE == "live":
        label, conf, answer, usage, latency = live_call(cfg, question)
        p_in, p_out = PRICES[kind]
        cost = (usage["in"] * p_in + usage["out"] * p_out) / 1e6
        return label, conf, answer, cfg["model"], usage, latency, cost
    label, conf = mock_slm(question) if kind == "slm" else mock_llm(question)
    answer = ANSWERS[label]
    usage, latency, cost = usage_for(kind, question, answer)
    name = f"mock-{'slm (Qwen2.5-1.5B)' if kind == 'slm' else 'llm (gpt-4o-mini)'}"
    return label, conf, answer, name, usage, latency, cost


def route(question, limit=None):
    limit = threshold() if limit is None else limit
    first = classify("slm", question)
    if first[1] >= limit:
        return {"result": first, "route": "slm", "slm": first}
    second = classify("llm", question)
    return {"result": second, "route": "llm_fallback", "slm": first}


@app.get("/health")
def health():
    return {"status": "ok", "mode": MODE, "threshold": threshold()}


@app.post("/runs", response_model=RunResult)
def runs(req: RunRequest):
    r = route(req.question)
    label, conf, answer, model, usage, latency, _ = r["result"]
    if r["route"] == "llm_fallback":
        latency += r["slm"][5]                     # the user waited for both calls
    return RunResult(run_id=str(uuid.uuid4())[:8], label=label, confidence=round(conf, 2), answer=answer,
                     model=model, route=r["route"], tokens=usage, latency_ms=int(latency))
