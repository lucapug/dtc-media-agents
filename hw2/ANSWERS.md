# Homework 2 — answers and runs

All six questions answered by running the notebooks' live cells with the
homework's modifications. The runs in this folder (`hw2/runs/`) replicate the
cells of `03-gpu-tools-marimo.py` / `04-judge-loop-marimo.py` (same code, the
homework's modifications only); the marimo ports next to them carry the same
modifications, so both tell the same story.

Run with the course venv: `.venv/bin/python hw2/runs/<driver>.py`.
Logs: `hw2/runs/*.log` · summaries: `hw2/runs/*_summary.json`.

## Answers

| Q | Question | Answer |
|---|---|---|
| Q1 | Tool calls with an Endpoint | **3** |
| Q2 | Images from a Job (`len(options)`) | **4** |
| Q3 | Cost of one image from the Q2 Job | **$0.03** |
| Q4 | PASS with the shorter brief | **2** |
| Q5 | Verdicts matching the reference (15 calls) | **15** |
| Q6 | Reviews in `card.reviews` with `Card(max_batches=1)` | **2** (`card.clips` is `None`) |

## Evidence

### Q1 — 3 tool calls (endpoint)

Leo's red bicycle keyframe: `hw2/runs/images/q1-leo-keyframe.png`
(generated as `out/quickstart/qwen_20261209-092203_ckt.png`).

```text
TOOL CALL (media_agent): start_endpoint({"model": "sana"})
TOOL CALL (media_agent): generate_image({"prompt": "Whimsical children's-book illustration: a shiny red bicycle ..."})
TOOL CALL (media_agent): stop_endpoint({"model": "sana"})
```

Endpoint `agent-sana-20261209-091751` was RUNNING in 170 s, stopped cleanly by
`finally: stop_endpoints()`; total 304 s ≈ 0.17 USD at the homework's 2.07 USD/h.

### Q2 — 4 images (`len(options)`)

`job_instructions` asked for 6 prompts. In our run the agent sent a single call
with 4 prompts — it read the tool's docstring ("Send 2 to 4 different prompts")
and self-capped, so no `ModelRetry` fired; either way the tool takes at most
`MAX_OPTIONS = 4` prompts, and `len(options)` after the run is 4.

```text
TOOL CALL (job_agent): generate_keyframe_options({"prompts": [...4 prompts...]})
```

Job `images-20261209-092511-1`, spot H100, COMPLETED: 4 keyframes of Leo's
bicycle, copied to `hw2/runs/images/image-0..3.png`.

### Q3 — cost per image

The Job ran 221.6 s (cold start: 214 s were start + load, 8 s generation), so
with the homework's formula and its fixed 2.07 USD/h:

```text
job_cost       = 221.6 / 3600 * 2.07 = 0.1274 USD
cost_per_image = 0.1274 / 4          = 0.0319 USD
```

Closest option: **$0.03**. (A faster cold start would push this toward $0.003;
ours is the measured value, and 0.0319 is much closer to 0.03.)

### Q4 — 2 of 3 PASS with the shorter brief

Judge = `image_judge_for(token_factory_model(MODEL_NAME))`, one pinned model
(`zai-org/GLM-5.3-Flash`), brief with `Must not show: people or faces` only.

| image | verdict | reference |
|---|---|---|
| 02-first-image.png | PASS | PASS |
| 2b_gift_under_stars.webp | RETRY (person) | RETRY |
| h100_k01_illustration.png | **PASS** | RETRY |

Exactly the lesson's point: without "readable text or letters" in the brief,
the judge no longer sees the signature in the corner — a false acceptance.

### Q5 — 15 of 15 match with the full brief

Full "Must not show" line restored, same pinned judge, 5 calls per image:

```text
02-first-image.png:        [PASS,  PASS,  PASS,  PASS,  PASS ]  (reference PASS)
2b_gift_under_stars.webp:  [RETRY, RETRY, RETRY, RETRY, RETRY]  (reference RETRY)
h100_k01_illustration.png: [RETRY, RETRY, RETRY, RETRY, RETRY]  (reference RETRY)
```

### Q6 — 2 reviews, no video

`Card(max_batches=1)`: the first replay batch is the two images that break the
brief, the judge reviews both (2 RETRYs), the tools refuse a second batch and
refuse a video without a PASS:

```text
len(card.reviews) = 2
  h100_k01_illustration.png: RETRY
  2b_gift_under_stars.webp:  RETRY
card.clips = None
```

## Cleanup

After the runs: `nebius ai endpoint list` — the run's endpoint was stopped and
then deleted; `nebius ai job list` — all Jobs COMPLETED, none unfinished.

## Cost of the whole homework

GPU ≈ 0.30 USD total (Q1 endpoint 304 s + Q2 Job 222 s at 2.07 USD/h) + Token
Factory tokens (18 judge calls in Q4/Q5, ~10 agent calls in Q6) — pennies.
