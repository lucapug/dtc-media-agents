# Nebius Media Toolkit — a portable library from this course

Status: design proposal (2026-12-19). Not started — extraction begins after HW3 and
the capstone. This note records WHAT to extract and HOW, so the future project starts
from a decision, not from archaeology.

## Goal

Future media-generation projects on Nebius should reuse the working code this course
produced — serverless GPU Jobs, spot interruption/resume, judged media, supervised
runs — without copying lesson code by hand into each new repo, and without importing
from the course repo (lesson code is upstream-managed and must stay untouched).

## Inventory: what is reusable, and which side it lives on

**Controller-side** (runs in your notebook / driver process):

| Source (lesson code) | Reusable piece | Notes |
|---|---|---|
| `01.../code/job_gen.py`, `02.../code/gpu_utils.py` | Endpoint/Job helpers, cost accumulation | module 1–2 versions; the M3 family supersedes most |
| `03.../code/batch_jobs.py` | `SpotBatch` (submit with receipts + `--dry-run` guard, `wait_for_jobs`, bucket mount, `collect_batch`, `contact_sheet`), `cli()` wrapper, `read_object`/`read_image`, PNG end-marker | the core Job runner; generic over the worker command |
| `03.../code/spot_resume.py` | `fingerprints` (3-layer completeness check), `first_snapshot`/`drawn_order_ids` resume protocol, `finished_time` fallbacks, `ResumeCost` (spot vs on-demand) | the interruption playbook |
| `03.../code/module2.py` | judge Agent (Gemma 3 27B via Token Factory, JSON-schema `response_format`, temperature 0), `Review` schema, `review_once` with trace receipts | judge = separate model from generator; key from `.env`, never to an agent |
| `03.../code/batch_costs.py` | `review_picture` (brief-parameterized, verdict cache by identity hash), `validate_png`, `score_setup`/`summarize` (cost per accepted asset), `terminal_timing` | the accounting layer: failed attempts stay in the spend |
| `03.../code/run_limits.py` | supervised-run controller: `run_with_limits`, `decide()` (deadline/budget/cumulative acceptance), `check_budget` pre-flight, `manifest.json` claim via `IfNoneMatch`, stop-reason taxonomy, `build_summary` counts (`generated`/`reviewed`/`unstarted`) | the supervision loop of 3.4 |
| `03.../code/lesson_runs.py` | local run bookkeeping (`live_id` claim pointers, `remember_run`, `previous_report`) | repo-agnostic as-is |

**Worker-side** (runs INSIDE the container; injected via `--inject-file`, never
imported by the controller):

| Source | Reusable piece | Notes |
|---|---|---|
| `03.../code/pause_worker.py` | draw + pause checkpoint (demo pattern) | template for pause/inspect workflows |
| `03.../code/limited_worker.py` | draw + wait-for-decision gate (`ready-N`/`decision-N` markers), local deadline via `SIGALRM` | the warm-worker supervision protocol |
| `04-run-limits.md` snippet | `complete_png` (end marker + `verify()` + `load()`) inside the worker: give the worker the full list again and let it skip complete files | the capstone resume pattern; add per-modality checks (voice/video) |

**Notebook layer** — the marimo template: isolated `mo` cell → path/env cell
(`NB_DIR`/`CODE` + optional `.env`) → file-presence asserts → certificate guard
(`nebius.base.tls_certificates.get_system_certificates()`) → pre-flight env table →
`run_live` switch + `require_live(what)` (`mo.stop`) → paying cells guarded →
separate `cleanup_live` switch → UI fields instead of `input()`, `mo.image`/`mo.md`
instead of `IPython.display`. Working examples: `code/nb-*-marimo.py` (module 3),
`02-multi-agent-media-workflows/code/0{2,3,4}-*-marimo.py`.

## Proposed shape

Follow the repo's own precedent (`examples/mediafactory`: hatchling package, CLI
entry point, tests in `[tool.pytest.ini_options]`):

- New top-level `examples/nebius_media/` package (later promotable to its own repo):
  - `nebius_media.jobs` — SpotBatch-family (from `batch_jobs.py`);
  - `nebius_media.resume` — fingerprints + snapshot protocol (from `spot_resume.py`);
  - `nebius_media.judge` — judge Agent + `review_picture` + cache (module2 + batch_costs);
  - `nebius_media.limits` — supervised controller + `LimitsSummary` models (run_limits + limits_models);
  - `nebius_media.workers/` — the container-side scripts, packaged as DATA (they are injected, not imported);
  - `nebius_media/runs.py` — lesson_runs generalized (run roots configurable);
  - `nebius_media.marimo_template.py` — the notebook skeleton as a starting point.
- Deterministic tests with FunctionModel/monkeypatch in `tests/` (repo pytest
  conventions); anything touching Nebius live goes to `scripts/`, never named
  `test_*`.

## Extraction rules (when the time comes)

1. **Copy, never import, from lesson code.** The course repo syncs upstream weekly;
   lesson files must remain pristine. Attribution: a header comment per module
   ("adapted from DataTalksClub/production-ai-agents-for-media-generation, MIT").
2. **One extraction PR per concern** (jobs → resume → judge → limits), each with
   tests green before the next.
3. **Generalize the kid-specific parts**: `kids.csv` rows become a `MediaOrder`
   protocol (id / name / prompt fields); the Christmas brief already parameterizes
   via `review_picture(..., brief=...)`.
4. **Pin models** (generator and judge) at extraction time; the platform-is-pixel
   rule means version drift changes outputs.
5. Defer until after: HW3 submission (needs the lesson code as-is) and the capstone
   (the FLF2V video step will add a `video` sibling to the judge/worker layers).

## Gotchas the toolkit must encode (learned the hard way)

- macOS SDK cert fix: symlink `/etc/ssl/cert.pem` → homebrew `openssl@3` cert; the
  marimo certificate guard catches wrong interpreters.
- `HF_TOKEN` passed by OUR code into Job/Endpoint env only — faster cold starts
  (~30 GB weights), never exposed to any agent.
- Quota is per-account reality, not docs (our project: 8 preemptible VMs; the
  lesson's "2 per region" is the new-account default). Quota permits the request;
  **spot capacity must exist at launch** (H100/H200 usually yes, L40S historically no).
- Billing is per-Job lifetime: startups, model loads and pauses all bill; savings
  math compares equal GPU-hours at both rates.
- Spot prices float (H100 eu-north1: 0.85 in early Dec 2026 → 2.276 on Dec 19);
  on-demand is stable (4.50 since Oct 2026). The public unauthenticated endpoint
  `https://api.nebius.cloud/billing/v1alpha1/spot-price` gives current rates —
  read it right before launch and feed the run's cost fields. Three mutually
  exclusive pricing modes: `--follows-spot-price` (uncapped, what the course
  uses), `--spot-pricing-policy-id` (capped spot maximum), `--on-demand`. A
  launcher worth having in the toolkit: pick follower vs cap vs regular by
  comparing today's spot rate to on-demand.
- Judge calibration is part of the pipeline: an uncalibrated judge yields 0 PASS
  regardless of batch size (module 3's `initial_reviews`); JSON schema via
  `response_format`, temperature 0, PASS/RETRY-only verdicts with mandatory fix.

## Open questions

- Own repo vs staying under `examples/` — decide at extraction time (CI, versioning,
  and reuse across projects argue for a repo).
- Keep marimo as the notebook layer for projects, or CLI-first with marimo as
  console? HW3's driver will tell.
- Voice/video completion checks: design with the capstone step, then fold back in.
- **Repair stage (triage)**: the judge's reasons classify defects — route
  localized artifacts (corner signatures, watermarks) to a scripted retouch
  (crop / region inpaint, deterministic, pinned) and semantic defects (missing
  or wrong subject) to regeneration with an amended prompt; re-judge either way.
  Regeneration fixes the ROOT CAUSE only when the defect is systematic (HW3 v1:
  171/190 signatures → prompt v2 fixed the fleet); for sporadic defects and for
  expensive assets (video clips regenerated from repaired keyframes) retouch
  wins. Cost rule: retouch preserves the good pixels; regenerate re-rolls the
  dice; both pay one re-judge.
