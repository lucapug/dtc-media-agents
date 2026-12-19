# Homework 3 — Factory Scale Challenge

One illustration per order for the 200 orders of
`examples/mediafactory/data/kids.csv`, on Nebius Serverless AI Spot H100 Jobs,
with a scripted interruption and a replacement Job, judged against a
personalized brief. Lesson code is imported, never modified.

## The idea

A storybook scene for each child (the homework's suggested personalization) with
Homework 1's prompt discipline: a fixed style prefix, the gift as the single
centered hero object, strict negatives (no people, no faces, no lettering, no
logos). The three CSV text fields (`wish`, `greeting`, `prompt`) and the judge
brief all derive from the same formula — `prepare_orders.py` for the CSV,
`runs/judge.py::build_brief` for the judge — so prompt and brief cannot drift
apart.

## Layout

| File | What it does |
|---|---|
| `prepare_orders.py` | Builds `orders.csv` (200 rows) and validates every row with the worker's own `KidProfile`. |
| `scripts/hw3_common.py` | Shared setup. Lesson code by import. The HW3 difference: Jobs are submitted with `--env HF_TOKEN=...` (authenticated Sana downloads; anonymous ones throttle and the download is billed as GPU time) and the printed command masks the token. |
| `scripts/run.py` | The driver: 8 groups of 25 on two parallel Spot slots; group 1 is cancelled after 5 pictures and resumed with only the missing orders; budget (5 USD) and wall deadline (120 min) refuse NEW Jobs, per-Job timeout 20m. Rerunnable: receipts reuse their Job. |
| `scripts/judge.py` | Gemma 3 27B via Token Factory, created once, reused across orders; per-order brief; verdict cache makes reruns free. |
| `scripts/summarize.py` | `summary.json` (the homework's exact template) + the four answers + the 3.2-style resume proof (replacement drew exactly its assigned orders, 0 redraws, original fingerprints unchanged). |
| `runs/` | Artifacts only (gitignored): logs, `run_state.json`, `judge_results.json`. |
| `orders.csv`, `summary.json` | The prepared input and the homework deliverable. |

## Run order

```bash
.venv/bin/python hw3/prepare_orders.py
.venv/bin/python hw3/scripts/run.py --pilot   # 3 orders, ~0.1 USD, gate before the full run
.venv/bin/python hw3/scripts/run.py           # the full run, ~2.3 USD, ~40 min wall
.venv/bin/python hw3/scripts/judge.py
.venv/bin/python hw3/scripts/summarize.py
```

Needs `hw3/.env` with `BUCKET`, `HF_TOKEN`, `NEBIUS_API_KEY` (gitignored; the
judge key is also read by `module2.py` from Module 2's `code/.env`). The spot
rate is read live from Nebius's public pricing endpoint at run start and
recorded in the state.
