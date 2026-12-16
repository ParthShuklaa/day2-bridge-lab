STATUS: TEMPLATE  (delete this line when you have filled the note in)

# Day 2 decision note: SLM vs LLM for invoice checks

Name / learner ID: <your name and ID>

Fill each section with numbers from `reports/day2_comparison.csv` and `reports/day2_summary.json`.

## 1. Results
| Model | Accuracy (%) | Avg latency (ms) | Cost for 20 questions (USD) |
| --- | --- | --- | --- |
| SLM | | | |
| LLM | | | |
| Router | | | |

## 2. Router threshold
Chosen threshold: <value>. Why: <which wrong SLM answers it stops, what share of questions still stays on the SLM, and what the next value up or down would cost>.

## 3. Where the SLM fails
<Look at the rows where slm_correct is 0. What do they have in common? (wording, synonyms, off-topic…)>

## 4. Temperature and tokens
<What temperature do you use for classification and why? How do tokens drive cost and latency in this app?>

## 5. Recommendation
<One or two lines a client would understand: which model handles which requests, and what it costs.>
