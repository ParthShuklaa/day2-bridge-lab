# Day 2 bridge sample: Express ↔ Python agent (SLM first, LLM fallback)

> **This sample is for practice and reference. It is NOT what Day 2 is evaluated on.**
> Tonight's evaluation runs on **your own capstone repo** (`pwc-lXX`), tagged `day2-submit` by **5:00 pm**.
> Use this sample to understand the seam, then do the graded steps in your capstone repo (section 6).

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
| `EXERCISES.md` | Your answers to the exercises |
| `tools/check_progress.py` | Your progress score (also runs on GitHub on every push) |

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
cd agent && pytest -q          # 5 passed
cd api && npm test             # 3 passed (uses a fake agent; Python doesn't need to run)
```

## 3. Exercises (20 minutes)

| # | Do this | You should see |
|---|---|---|
| 1 | Click **easy**, **unsure** and **off-topic** | Green **SLM** badge for easy; amber **LLM fallback** for unsure and off-topic |
| 2 | In `.env`, set `ROUTER_THRESHOLD=0.95`, restart the agent, ask the easy question again | It now falls back too: safer, slower, more expensive |
| 3 | Set it to `0.5`, restart, ask **unsure** again | It stays on the SLM. Is that answer good enough? |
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

## 5. Check in your progress (every 20–30 minutes)

1. Write your answers in **`EXERCISES.md`**: replace every `TODO`.
2. Check your score:
```
python tools/check_progress.py
```
It runs both test suites, checks that no key or `.env` is committed, counts your answers and writes **`PROGRESS.md`** (score out of 10).
3. Commit and push:
```
git add -A
git commit -m "Bridge lab: exercises 1-3 done"
git push
```
4. On GitHub, open the **Actions** tab: the **Progress check** runs on every push. ✅ means the tests pass; open the run to see your score table.
5. When you're done, tag it:
```
git tag bridge-lab-done && git push --tags
```
**Never commit `.env`** (it's in `.gitignore`).

## 6. Complete Day 2: graded, in YOUR capstone repo, by 5:00 pm

This is what the evaluator scores at 5:25 pm. Run these in your **capstone repo** (`pwc-lXX`), not here:

| Step | Command / file | Checks |
|---|---|---|
| 1 | `cd agent-service` → `python -m app.compare` (creates `reports/day2_comparison.csv`) | 2 |
| 2 | Set `router.confidence_threshold` in `projects/<id>/project.yaml`; rerun step 1; keep the cheapest value that meets your accuracy | 3, 4, 7 |
| 3 | Fill in `docs/decision_note.md` with numbers from the CSV, explain temperature and token effects, **delete the `STATUS: TEMPLATE` line** | 6, 7, 8 |
| 4 | In React, ask an easy, a hard and an off-topic question; the badge shows SLM or LLM | 5, 10 |
| 5 | `python tools/check_progress.py --day 2`: every automated check passes | 1–5 |
| 6 | No keys anywhere except `.env` | 9 |

Then submit:
```
git add -A
git commit -m "Day 2: comparison, router threshold, decision note"
git tag day2-submit
git push && git push --tags
```

**How this sample maps to your capstone:**

| Here | In your capstone repo |
|---|---|
| `agent/app.py` → `POST /runs` | `agent-service/app/main.py` |
| `ROUTER_THRESHOLD` in `.env` | `router.confidence_threshold` in `projects/<id>/project.yaml` |
| `api/server.js` → `POST /api/ask` | `api/src/routes/ask.js` |
| `api/public/index.html` badge | `web/src/pages/Ask.jsx` |
