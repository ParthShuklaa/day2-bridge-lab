# Capstone blueprint: how to start and build your project

PwC Full-Stack AI pilot · Days 2–6 · for learners

Every learner builds the **same system** on **their own project**. The structure, the endpoints, the daily build and the panel test are identical for all 11 projects; only the domain values change. Learn the pattern once, and you can read anyone's capstone.

---

## 1. Your project pack (`projects/<your-id>/`)

| File | What it holds | When you use it |
|---|---|---|
| `brief.md` | Problem, users, risky action, tools, success at the panel | Read first, on Day 2 |
| `project.yaml` | Roles, router labels, threshold, risky action, tools, PII fields, limits, evaluation pass mark | Tune the values marked `# CHANGE` during the week |
| `questions.jsonl` | 20 labelled questions (5 hard, some off-topic) | Day 2 comparison, Day 4 evaluation |
| `kb.jsonl` | A small knowledge base | Day 2 chain, Day 3 retrieval |

Everything outside `projects/<your-id>/`, `docs/` and the labels in `web/src/pages/` is shared starter code: read it, don't rewrite it.

---

## 2. The architecture (the same for everyone)

```
React ──► Express ──────────────────────────► Python agent service
          login, RBAC, audit log, zod

          POST /api/ask              ──►  POST /runs              start a run
          GET  /api/runs/:id/stream  ──►  GET  /runs/{id}/stream  live steps (server-sent events)
          POST /api/runs/:id/approve ──►  POST /runs/{id}/approve manager only (from Day 3)
          GET  /api/runs/:id/trace   ──►  GET  /runs/{id}/trace   tokens, cost, latency
```

**Rules**
- React talks only to Express, never to the agent.
- The JWT never leaves Express. The agent receives only `question`, `user_id` and `role`.
- RBAC and the audit log live in Express.
- Keys live only in `.env`, which is never committed.

The 4 endpoints never change. What grows each day is what happens **inside** `POST /runs`.

---

## 3. The build, day by day

| Day | Inside `POST /runs` | You change | Artifact you commit |
|---|---|---|---|
| 2 | SLM router → retrieve → answer (LCEL chain) | `router.confidence_threshold` | `reports/day2_comparison.csv`, `reports/day2_summary.json`, `docs/decision_note.md` |
| 3 | LangGraph agent with your 3 read tools; pauses before the risky action | Your tools and the approval rule | A run that waits for manager approval and then resumes; audit rows |
| 4 | Tracing, guardrails (PII, prompt injection), evaluation gate in CI | `pii_fields`, `eval.pass_threshold`, golden test cases | Trace screenshot, evaluation report, a red then green CI run |
| 5 | Supervisor with Retriever, Analyst and Actioner agents; turn and token limits; deploy | `limits.max_turns`, `limits.token_budget`, agent permissions | Permission table, live URL |
| 6 | Panel: live walkthrough plus a change request | — | Evidence checklist |

---

## 4. The 11 projects: one pattern, 3 read tools + 1 risky action

| Learner | Project id | Project | Roles (analyst / manager) | Router labels | Read tools | Risky action (needs approval) |
|---|---|---|---|---|---|---|
| L01 (trainer demo) | `invoice-compliance` | Invoice Compliance Agent | Finance analyst / Finance manager | invoice_check, contract_question | search_contracts, get_invoice, compare_terms | `create_exception_ticket` |
| L02 | `audit-evidence` | Audit Evidence Assistant | Audit associate / Audit manager | control_testing, evidence_request | search_evidence, get_control, compare_evidence | `mark_control_tested` |
| L03 | `expense-policy` | Expense Policy Checker | Expense reviewer / Expense approver | claim_review, policy_question | search_policy, get_claim, check_limits | `decide_claim` |
| L04 | `vendor-onboarding` | Vendor Onboarding Agent | Procurement analyst / Procurement manager | kyc_check, onboarding_status | search_vendor_docs, get_vendor, screen_sanctions | `activate_vendor` |
| L05 | `it-service-desk` | IT Service Desk Triage | Service desk agent / Service desk lead | access_issue, incident | search_kb, get_ticket, check_user | `reset_access` |
| L06 | `contract-clause-risk` | Contract Clause Risk Reviewer | Contract analyst / Legal counsel | clause_review, playbook_question | search_playbook, get_clause, compare_clause | `send_redlines` |
| L07 | `hr-policy-leave` | HR Policy and Leave Assistant | Employee / HR business partner | leave_request, policy_question | search_policy, get_leave_balance, check_calendar | `submit_leave_request` |
| L08 | `cloud-cost` | Cloud Cost Optimisation Agent | FinOps analyst / Cloud platform owner | cost_analysis, resource_action | search_costs, get_resource, find_idle | `change_resource` |
| L09 | `regulatory-tracker` | Regulatory Change Tracker | Compliance analyst / Chief compliance officer | circular_summary, policy_mapping | search_circulars, get_policy, map_impact | `create_policy_task` |
| L10 | `sales-proposal` | Sales Proposal Builder | Sales executive / Sales director | proposal_draft, pricing_question | search_past_wins, get_rate_card, build_quote | `send_proposal` |
| L11 | `incident-postmortem` | Incident Postmortem Agent | Site reliability engineer / Engineering manager | incident_analysis, fix_tracking | search_logs, get_incident, build_timeline | `publish_postmortem` |

Your learner ID and project are in the batch chat. Every project also has the label `other` for off-topic questions, which always fall back to the LLM.

---

## 5. How to start (Day 2, about 20 minutes)

0. **Get your own copy (Fork, not template):** open https://github.com/ParthShuklaa/pwc-capstone-learner → **Fork** → owner: your account, repository name `pwc-<your-learner-id>` (for example `pwc-l07`) → **Create fork**. A fork keeps the course history, so each morning's `git merge upstream/dayN` works. Then open your fork's **Actions** tab and click **I understand my workflows, go ahead and enable them**. Clone it:
   ```
   git clone https://github.com/<your-username>/pwc-<your-learner-id>.git
   cd pwc-<your-learner-id>
   git remote add upstream https://github.com/ParthShuklaa/pwc-capstone-learner.git
   ```
   Post your repo link in the batch chat.
1. Read `projects/<your-id>/brief.md` and `project.yaml`.
2. Copy `.env.example` to `.env` and set `PROJECT=<your-id>`. Keep `MODE=mock` until the trainer says the live endpoints are ready.
3. Start the 3 terminals:
   ```
   # 1. Agent service (Python)
   cd agent-service
   python -m venv .venv
   .venv\Scripts\activate            (macOS/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   uvicorn app.main:app --port 8001 --reload

   # 2. API (Node)
   cd api && npm install && npm run dev

   # 3. Web (React)
   cd web && npm install && npm run dev
   ```
4. Open http://localhost:5173 and log in as `analyst / analyst123` (or `manager / manager123`).
5. Ask 3 questions from your `questions.jsonl`: one easy, one hard, one off-topic. Check that the badge shows SLM or LLM, with tokens and latency.
6. Follow `docs/DAY2_LAB.md`.

---

## 6. Every day

**Morning** (get the new day's starter code)
```
git fetch upstream && git merge upstream/dayN    # N = today's day
```
Read last evening's `reports/dayN.md` and fix each open weak-area issue with a commit that says `fixes #<issue number>`.

**During the lab**: commit small and often. Check yourself any time:
```
python tools/check_progress.py --day N
```

**By 5:00 pm**: add today's section to `progress/DAILY_LOG.md` (score, what you did, blockers), then:
```
git add -A
git commit -m "Day N: <what you did>"
git tag dayN-submit
git push && git push --tags
```
Resubmitting after tagging: `git tag -f dayN-submit && git push && git push -f --tags`

The evaluator runs at 5:25 pm: 10 checks, 0–2 points each, out of 20. Bands: 17–20 on track · 12–16 gaps · 0–11 at risk.

---

## 7. Success at the panel (Day 6)

A user asks a question in React → the agent finds the facts with its tools → it proposes the risky action → a manager approves it → every step shows in the trace and the audit log.

The panel asks you to:
- Walk through the backend for 5 minutes, live, without AI tools.
- Show one decision you made and one AI suggestion you rejected.
- Handle a change request delivered at 2:00 pm: update the plan first, then contract, tests and code.

**Evidence to bring:** graph and run walkthrough, trace screenshot, evaluation report with CI gate, guardrail test results, SLM vs LLM decision note, per-agent permission table, live URL.

---

## 8. Where to look when stuck

| Need | Look in |
|---|---|
| Today's steps | `docs/DAYN_LAB.md` |
| The 4-endpoint contract | `docs/ARCHITECTURE.md` |
| Python if you know JavaScript | `docs/JS_PYTHON_CHEATSHEET.md` |
| Words you don't know | `docs/GLOSSARY.md` |
| Errors | `docs/TROUBLESHOOTING.md` |
| Your score so far | `python tools/check_progress.py --day N` → `progress/PROGRESS.md` |

**Stretch goals for every project:** port the agent to LangGraph.js · add one more tool · add a second SLM and compare.
