# Day 2 bridge sample: Express ↔ Python agent (SLM first, LLM fallback)

> **Day 2 submission repo.** Complete section 6 and push with the tag `day2-submit` by **5:00 pm**.
> Section 5 shows how to check your progress (score out of 20) before you submit.

> **Starting your capstone?** Read [docs/CAPSTONE_BLUEPRINT.md](docs/CAPSTONE_BLUEPRINT.md): the common blueprint for all 11 capstone projects.

```
Browser ──► Express  POST /api/ask ──► Python agent  POST /runs
            (zod validation,            ├─ SLM answers first (label + confidence)
             no token forwarded,        └─ confidence < threshold → LLM fallback
             audit log, latency)        returns label, answer, model, route, tokens, latency
```

| Folder | What it is |
|---|---|
| `agent/` | Python FastAPI service: `POST /runs`, Pydantic models, router with fallback, 5 tests |
| `api/` | Node Express API: `POST /api/ask`, zod validation, one HTML page with the model badge, 3 tests |
| `.env.example` | Settings: `MODE=mock` (no keys) or `live` (vLLM / Ollama / OpenAI-compatible) |
| `agent/questions.jsonl` | 20 labelled questions for the comparison |
| `agent/router.yaml` | Your router threshold (committed) |
| `agent/compare.py` | Day 2 comparison: writes `reports/day2_comparison.csv` and `reports/day2_summary.json` |
| `docs/decision_note.md` | Your Day 2 decision note (template) |
| `EXERCISES.md` | Optional: your answers to the exercises |
| `tools/check_progress.py` | Your Day 2 score out of 20 (also runs on GitHub on every push) |

## 0. Get your own copy (2 minutes)

1. Open **https://github.com/ParthShuklaa/day2-bridge-lab** and click **Use this template → Create a new repository**.
2. Owner: **your** GitHub account. Name: `day2-bridge-lab-<your-learner-id>` (for example `day2-bridge-lab-l07`). Visibility: **Public** (or Private and add your trainer as a collaborator).
3. Clone **your** copy and open it in VS Code:
```
git clone https://github.com/<your-username>/day2-bridge-lab-<your-learner-id>.git
cd day2-bridge-lab-<your-learner-id>
```
4. Send your repo link to the trainer in the batch chat.

## 1. Run it (10 minutes)

You need **Python 3.10+** and **Node 18+**. Open two terminals in the repo folder.

First, once: copy the settings file.
```
copy .env.example .env        (Windows cmd)
cp .env.example .env          (macOS / Linux)
```

**Terminal 1: Python agent**
```
cd agent
python -m venv .venv
.venv\Scripts\activate         (Windows)   |   source .venv/bin/activate   (macOS / Linux)
pip install -r requirements.txt
uvicorn app:app --port 8001 --reload
```
Check: http://localhost:8001/health shows `{"status": "ok", "mode": "mock", ...}`.

**Terminal 2: Express API**
```
cd api
npm install
npm start
```
Open **http://localhost:3000** and click **Ask**.

## 2. Run the tests
```
cd agent && pytest -q          # 6 passed
cd api && npm test             # 3 passed (uses a fake agent; Python doesn't need to run)
```

## 3. Exercises (20 minutes)

| # | Do this | You should see |
|---|---|---|
| 1 | Click **easy**, **unsure** and **off-topic** | Green **SLM** badge for easy; amber **LLM fallback** for unsure and off-topic |
| 2 | In `agent/router.yaml`, set `confidence_threshold: 0.95`, ask the easy question again (no restart needed) | It now falls back too: safer, slower, more expensive |
| 3 | Set it to `0.5`, ask **unsure** again | It stays on the SLM. Is that answer good enough? |
| 4 | Send `{"question": "hi"}` to `/api/ask` (e.g. with `curl` or the REST client) | `400` from Express: zod stops it before the agent |
| 5 | Stop the agent and ask again | `502 Agent service unreachable`, a clear error and no crash |
| 6 | Read `api/server.js`: what goes to the agent? | Only `question`, `user_id` and `role`. Never a password or a JWT |
| 7 | *(Live)* Start vLLM or Ollama, set `MODE=live` and the `SLM_*` / `LLM_*` values, restart | Same page, real models. Only `.env` changed, not the code |

curl example for exercise 4:
```
curl -X POST http://localhost:3000/api/ask -H "Content-Type: application/json" -d "{\"question\": \"hi\"}"
```

## 4. Live mode
```
# vLLM on a GPU machine
vllm serve Qwen/Qwen2.5-1.5B-Instruct --port 8000
# or Ollama on a laptop
ollama pull qwen2.5:1.5b      ->  SLM_BASE_URL=http://localhost:11434/v1  SLM_MODEL=qwen2.5:1.5b
```
Set `MODE=live`, the `SLM_*` and `LLM_*` values in `.env`, and restart the agent. Keys go in `.env` only.

## 5. Check your progress

```
python tools/check_progress.py
```
It runs the same 10 checks as the Day 2 evaluation (0, 1 or 2 points each, out of 20) and writes `PROGRESS.md`.
A fresh copy scores 12/20; section 6 brings it to 20/20. The same check runs on GitHub on every push (**Actions** tab).

## 6. Complete Day 2 and submit (by 5:00 pm)

| Step | Do this | Checks |
|---|---|---|
| 1 | `cd agent` → `python compare.py`. It writes `reports/day2_comparison.csv` (20 rows) and `reports/day2_summary.json` | 2 |
| 2 | Change `confidence_threshold` in `agent/router.yaml`, run `python compare.py` again, and keep the cheapest value that meets your accuracy (try 0.5, 0.6, 0.75, 0.8, 0.9) | 3, 4, 7 |
| 3 | Fill in `docs/decision_note.md` with numbers from the CSV. It must mention **accuracy, latency, cost, threshold, temperature, token**. Delete the `STATUS: TEMPLATE` line | 6, 7, 8 |
| 4 | Run both services and ask an easy, an unsure and an off-topic question at http://localhost:3000; the badge shows SLM or LLM | 5, 10 |
| 5 | From the repo root: `python tools/check_progress.py`; aim for 20/20 | all |
| 6 | Keys only in `.env`, never committed | 9 |

**Submit** (from the repo root):
```
git add -A
git commit -m "Day 2: comparison, router threshold, decision note"
git tag day2-submit
git push && git push --tags
```
Already tagged and need to resubmit?
```
git tag -f day2-submit && git push && git push -f --tags
```
Then post your repo link in the batch chat.

**How this maps to the capstone:** `agent/app.py` → `agent-service/app/main.py` · `agent/router.yaml` → `router.confidence_threshold` in `project.yaml` · `api/server.js` → `api/src/routes/ask.js` · the page badge → `web/src/pages/Ask.jsx`.
