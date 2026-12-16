"""Python agent service: POST /runs. The SLM answers first; low-confidence questions fall back to the LLM.

Run:  uvicorn app:app --port 8001 --reload
"""
import os
import re
import time
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel, Field

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

MODE = os.getenv("MODE", "mock")                                  # CHANGE: mock | live
THRESHOLD = float(os.getenv("ROUTER_THRESHOLD", "0.75"))           # CHANGE: router confidence threshold
SLM = {"base_url": os.getenv("SLM_BASE_URL", "http://localhost:8000/v1"),   # vLLM or Ollama
       "model": os.getenv("SLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct"), "key": os.getenv("SLM_API_KEY", "EMPTY")}
LLM = {"base_url": os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
       "model": os.getenv("LLM_MODEL", "gpt-4o-mini"), "key": os.getenv("LLM_API_KEY", "")}

LABELS = ["RATE_ABOVE_CONTRACT", "LATE_INVOICE", "FREIGHT_NOT_ALLOWED", "DUPLICATE", "OK", "OFF_TOPIC"]
SYSTEM = ("You check vendor invoices. Classify the question with one label from: " + ", ".join(LABELS) +
          '. Reply with JSON only: {"label": "...", "confidence": 0.0-1.0, "answer": "one line"}')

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
CUES = [("freight", "FREIGHT_NOT_ALLOWED", 0.92), ("transport", "FREIGHT_NOT_ALLOWED", 0.80),
        ("same po", "DUPLICATE", 0.90), ("days after", "LATE_INVOICE", 0.88), ("bills", "RATE_ABOVE_CONTRACT", 0.86),
        ("charged", "RATE_ABOVE_CONTRACT", 0.70), ("paid", "OK", 0.82), ("payment", "OK", 0.84)]
ANSWERS = {"RATE_ABOVE_CONTRACT": "The rate is above the contract rate; raise an exception.",
           "LATE_INVOICE": "Invoices must be raised within 30 days of delivery.",
           "FREIGHT_NOT_ALLOWED": "The vendor pays freight; reject the freight line.",
           "DUPLICATE": "Same PO and amount as an earlier invoice: put it on hold.",
           "OK": "A valid invoice is paid within 45 days.",
           "OFF_TOPIC": "I can only help with invoice checks."}


def mock_slm(question):
    q = question.lower()
    for cue, label, conf in CUES:
        if cue in q:
            return label, conf
    return "OK", 0.45                  # unsure -> will fall back


def mock_llm(question):
    q = question.lower()
    if not re.search(r"inv|invoice|vendor|po\b|freight|payment|rate", q):
        return "OFF_TOPIC", 0.95
    label, _ = mock_slm(question)
    return label, 0.95


# ---------------------------------------------------------------- live models (OpenAI-compatible)
def live_call(cfg, question):
    import json
    from openai import OpenAI
    client = OpenAI(base_url=cfg["base_url"], api_key=cfg["key"] or "EMPTY")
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
    return label, conf, answer, usage


@app.get("/health")
def health():
    return {"status": "ok", "mode": MODE, "threshold": THRESHOLD}


@app.post("/runs", response_model=RunResult)
def runs(req: RunRequest):
    t0 = time.time()
    tokens_in = (len(SYSTEM) + len(req.question)) // 4
    if MODE == "live":
        label, conf, answer, usage = live_call(SLM, req.question)
        model, route = SLM["model"], "slm"
        if conf < THRESHOLD:
            label, conf, answer, usage = live_call(LLM, req.question)
            model, route = LLM["model"], "llm_fallback"
    else:
        label, conf = mock_slm(req.question)
        model, route = "mock-slm (Qwen2.5-1.5B)", "slm"
        if conf < THRESHOLD:
            label, conf = mock_llm(req.question)
            model, route = "mock-llm (gpt-4o-mini)", "llm_fallback"
        answer = ANSWERS[label]
        usage = {"in": tokens_in, "out": len(answer) // 4}
    return RunResult(run_id=str(uuid.uuid4())[:8], label=label, confidence=round(conf, 2), answer=answer,
                     model=model, route=route, tokens=usage, latency_ms=int((time.time() - t0) * 1000))
