# Homework 3 — answers and runs

Factory Scale Challenge: one illustration per order for the 200 orders of
`examples/mediafactory/data/kids.csv`, on Spot H100 Serverless Jobs, with a
scripted interruption + replacement Job, a Gemma 3 judge against a personalized
brief, and limits chosen before launch. Drivers: `hw3/scripts/` (lesson code
imported, never modified). Reproduce: see `hw3/README.md`.

Three generation runs were executed while chasing the acceptance floor. The
DELIVERED run is **hw3-run2**; v1 and the v3 retouch diagnostic are documented
below as evidence. Every run honored the pre-declared limits: budget 5.00 USD,
wall deadline 120 min, per-Job timeout 20m, acceptance floor 0.70.

## Answers (delivered run: hw3-run2)

| Q | Question | Answer |
|---|---|---|
| Q1 | Minutes from the first Job submission to the end of the run | **36.0 min** |
| Q2 | Highest number of Spot Jobs running at once | **2** |
| Q3 | Estimated cost of the illustration run, including recovery and reviews | **2.3845 USD** (GPU 2.3663…2.3682 + judge 0.0163, spot rate 2.276 USD/h read live) |
| Q4 | Previously saved pictures the replacement Job drew again | **0** |

`summary.json` (hw3/summary.json) carries the full template: 200 records,
outcome `acceptance_rate_below_minimum` — the acceptance floor stopped the run,
reported per the homework's rule. Costs in Q3 exclude the ~2.6 USD of the v1
attempt and the pilot (see the investigation below; full-fleet spend ≈ 5.03 USD).

## The run (hw3-run2)

- **Wave 1**: g1 + g2 submitted together (peak 2). **Interruption**: g1
  cancelled with **11 complete PNGs** (k01–k11) — its checkpoint snapshot
  (`before-resume`-style fingerprints) recorded 11 complete illustrations;
  3 more drawings were lost as torn uploads during the cancel grace period and
  correctly excluded by the 3-layer completeness check.
- **Replacement**: `g1-resume` received exactly k12–k25 (14 orders) with the
  same limits; the proof asserts passed — drawn-from-timings == assigned,
  0 redraws, original fingerprints unchanged (post-cancel grace had let the
  worker draw up to 24/25, so 4 torn uploads + 1 never-started order were the
  recovery set — see `run_state_hw3-run2.json`).
- Waves continued g3…g8, two at a time. Budget and deadline never hit.
- Judge: Gemma 3 27B via Token Factory, created once, per-order brief,
  verdict cache by identity hash.

## The quality investigation (why the floor tripped)

| Run | Prompt/brief strategy | Judge verdicts | Outcome |
|---|---|---:|---|
| v1 `hw3-run1` | brief audited the whole illustration prompt; short negatives | 10/200 PASS (5%) | floor tripped |
| v2 `hw3-run2` (delivered) | brief = checklist ONLY; explicit anti-signature negatives | 2/200 PASS (1%) | floor tripped |
| v3 `hw3-run3` (diagnostic, not delivered) | corner feather-blur retouch of the 198 RETRYs | 3/200 PASS (2%) | repair insufficient |

Findings, each backed by evidence:

1. **The corner signature is model-baked, not prompt-controllable.** 188/190
   v2 RETRYs cite signatures/letters/numbers/text. Confirmed visually
   (`runs/inspect_k07.png`: artist signature bottom-right on a passing-quality
   illustration). Confirmed socially: the course Slack has the same report for
   HW2 ("all images had a handwritten signature or monogram in the
   bottom-right corner"), with the instructor's guidance *"no need of post
   processing for sure"* (regeneration is the expected route).
2. **Negation priming**: v2's longer, more explicit anti-text negatives made
   the pass rate WORSE (5% → 1%). Naming the defect in words evokes it.
3. **Cheap retouch is insufficient**: v3 blurred both bottom corners
   (feather-blur, deterministic) — still 2%, because the artifacts are
   whole-image (book spines, object markings), not corner-localized. A real
   repair stage needs defect detection + inpainting, or a different model
   revision. Per the instructor's guidance the retouched set was NOT delivered;
   it remains a quantified diagnostic.
4. **Regeneration economics**: clean-roll rate ~1–5% per prompt → ~10–50 rolls
   per accepted asset → ~2–9 USD extra GPU for 188 assets. Not viable within
   the homework budget with this worker revision; viable only with a model
   revision that does not sign its work.

The judge itself was validated, not guessed: verdicts checked by eye
(`runs/inspect_k07.png`), and a format probe (`runs/judge_probe.py`) that
isolated a Gemma/Token Factory quirk — `module2.live_judge()` sends two
consecutive system messages (instructions + PromptedOutput schema) and the
endpoint answers 400 "Conversation roles must alternate". Fix: JSON schema
enforced server-side via `response_format`, checklist inside the user message
(`hw3/scripts/judge.py::build_judge`).

## Cost accounting

| Item | USD |
|---|---:|
| pilot (3 orders, gate before the full run) | 0.2457 |
| v1 GPU (9 Jobs, incl. interrupted + replacement) | 2.3663 |
| v2 GPU (9 Jobs, delivered) | 2.3682 |
| judges (pilot + v1 + v2 + v3 diagnostic) | 0.0516 |
| **Total HW3 investigation spend** | **≈ 5.03** |
| Delivered run (hw3-run2), as reported in Q3 | 2.3845 |

Spot rate at launch: 2.276 USD/h for H100 eu-north1 (read live from Nebius's
public pricing endpoint; it tripled since early December — budgets must be
computed at launch-time rates).

## Cleanup

`nebius ai job list` after the runs: 31 COMPLETED, 3 CANCELLED, 10 FAILED —
**nothing active**, nothing billing.

## Learning in Public (post draft)

```text
Completed Module 3 of Production AI Agents for Generative Media!

I generated 200 personalized illustrations on Nebius Serverless AI, with 2 Spot H100 Jobs running at once.
The run took 36 minutes and cost about 2.4 USD, including recovery and judge reviews.
I interrupted one Job mid-run: its replacement drew the 14 missing illustrations and redrew 0 previously saved pictures.

The plot twist: my self-chosen quality floor (70% judge pass rate) tripped — the worker's Sana revision bakes an artist signature into almost every image. Two prompt strategies and a retouch diagnostic later, the verdict is clear: the limit did its job — it priced a model defect before it could leave the factory. Limits are not bureaucracy; they are the cheapest way to find out what your generator really is.

My code: <LINK>

@DataTalksClub @Nebius
```
