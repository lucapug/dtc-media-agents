# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "pillow",
#     "pydantic",
# ]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App()


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(r"""
    # Homework 1 — GPU Media Worker: casting Il Cuoco

    Run this notebook on your **laptop**. It calls Sana, an open text-to-image model, on a Nebius Serverless AI Endpoint, and generates **10 chef candidates in one run**: one startup, one model load, ten generations — the exact shape Homework 1 asks for.

    The creative idea: **the casting of a chef character**. The winner becomes the reference sheet (the *anchor*) that keeps one chef identity across 100 Italian recipes in the capstone project, `cuoco-factory`. So this homework doubles as stage 0 of the capstone — but the homework itself stays on open models and Nebius services only. The second, frontier-model casting leg lives in the capstone repo.

    Guide: [homework.md](../cohorts/2026/homework/01-consistent-media-generation-on-serverless-gpus/homework.md). Answers: [hw1/README.md](README.md).

    > **marimo note:** reactivity means a stale cell that calls the Endpoint bills again. The PNG cache (lesson 02's `cached_image`) makes repeats of step 3 free as long as prompt, seed and settings are unchanged; the readiness call in step 2 is cheap. Run top to bottom, and only re-run stale cells when you mean to.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    > ⚠️ **Read this first**
    >
    > 💸 **Prices here are examples only.** For real prices see [Compute pricing](https://docs.nebius.com/compute/resources/pricing) and [spot prices](https://docs.nebius.com/signup-billing/spot-pricing). Run on a **preemptible (spot)** GPU when you can: cheaper, and it leaves credits for the next modules.
    >
    > 🧹 **Stop the Endpoint when you're done.** It bills while it is `RUNNING`, idle or not — even after a failed run. Check **Billing → Usage** the next day.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 1. Connect to your Endpoint

    Create the Sana Endpoint in the web console first (lesson 02 recipe, `gpu-l40s-a`). Fill `BASE_URL=` and `TOKEN=` in the module's `code/.env` before you start — the browser can't do hidden `getpass` input, and `setup_endpoint()` reads the file instead of asking. The token is never echoed; treat it like a password.
    """)
    return


@app.cell
def _():
    import json
    import statistics
    import sys
    import time
    from pathlib import Path

    _module = "01-consistent-media-generation-on-serverless-gpus"
    _hw_candidates = [Path.cwd() / "hw1", Path.cwd()]
    HW = next((p for p in _hw_candidates if (p / "candidates.json").is_file()), None)
    _code_candidates = [Path.cwd() / _module / "code", Path.cwd().parent / _module / "code", Path.cwd() / "code"]
    CODE = next((p for p in _code_candidates if (p / "common.py").is_file()), None)
    assert HW and CODE, "Run from the repository root (or from hw1/): candidates.json and the module code/ folder must be findable"
    sys.path.insert(0, str(CODE))

    import common
    from image import ImageGenerator, cached_image, image_comparison, request_id
    from models import SANA

    return (
        HW,
        ImageGenerator,
        SANA,
        cached_image,
        common,
        image_comparison,
        json,
        request_id,
        statistics,
        time,
    )


@app.cell
def _(common):
    base, token = common.setup_endpoint()
    return base, token


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. The casting brief

    Ten candidates, one brief: same style prefix, same scene, same seed and settings — only the chef description and the pose change. That isolates what we are casting for: **the face and the personality**, not the art style. The brief (with the selection criteria) is in [hw1/candidates.json](candidates.json), kept in sync with the capstone repo so the frontier leg runs on the exact same prompts.
    """)
    return


@app.cell
def _(HW, json):
    brief = json.loads((HW / "candidates.json").read_text())
    settings = brief["settings"]


    def build_prompt(candidate: dict) -> str:
        return (
            f"{brief['style_prefix']}, full body portrait of {candidate['chef']}, "
            f"{candidate['pose']}, {brief['scene_suffix']}"
        )


    return brief, build_prompt, settings


@app.cell
def _(ImageGenerator, SANA, base, token):
    generator = ImageGenerator(endpoint=base, token=token, model=SANA.model)
    return (generator,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. One run: readiness, then ten candidates

    `wait_ready` polls `/v1/models` until the server answers with a model list — `RUNNING` alone just means the container started. For the homework's cost split, readiness is our measured **model load** (`ready_s`); the Endpoint's **startup** (container pull + boot) is visible in the console timestamps, not from here, so it is recorded as a console note rather than a number.

    The cache keys on model + prompt + seed + settings: re-running this cell re-uses any PNG that is already on disk and bills only for the missing ones.
    """)
    return


@app.cell
def _(
    HW,
    base,
    brief,
    build_prompt,
    cached_image,
    common,
    generator,
    request_id,
    settings,
    time,
    token,
):
    run_folder = HW / "assets" / "open"
    run_folder.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    common.wait_ready(base, token, deadline_s=600)
    ready_s = time.perf_counter() - t0

    records = []
    for candidate in brief["candidates"]:
        prompt = build_prompt(candidate)
        request = {
            "model": generator.model,
            "prompt": prompt,
            "seed": settings["seed"],
            "size": settings["size"],
            "num_inference_steps": settings["num_inference_steps"],
            "guidance_scale": settings["guidance_scale"],
        }
        expected = run_folder / f"{candidate['slug']}-{request_id(**request)}.png"
        cached = expected.exists()

        path = cached_image(
            generator,
            run_folder,
            prompt,
            seed=settings["seed"],
            name=candidate["slug"],
            size=settings["size"],
            num_inference_steps=settings["num_inference_steps"],
            guidance_scale=settings["guidance_scale"],
        )
        records.append({
            "id": candidate["id"],
            "slug": candidate["slug"],
            "prompt": prompt,
            "seed": settings["seed"],
            "file": path.name,
            "bytes": path.stat().st_size,
            "sha256": common.asset_record(path)["sha256"],
            "latency_s": None if cached else generator.last_s,
        })
        shown = "cached" if cached else f"{generator.last_s:.2f} s"
        print(f"{candidate['id']} {candidate['slug']:<24} {shown}")

    return ready_s, records, run_folder


@app.cell
def _(mo):
    mo.md(r"""
    ## 4. Manifest

    One JSON next to the PNGs: spec pins (model, revision, variant, GPU), the brief's settings, per-candidate latency and sha256, and the readiness time. The capstone repo gets a copy of this manifest under `casting/runs/` — it is the provenance every later asset references.
    """)
    return


@app.cell
def _(SANA, common, json, records, run_folder, settings, statistics):
    from datetime import datetime, timezone

    real_latencies = [r["latency_s"] for r in records if r["latency_s"] is not None]
    manifest = {
        "schema_version": 1,
        "leg": "open",
        "run_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "spec": {
            "model": SANA.model,
            "revision": SANA.model_revision,
            "variant": SANA.variant,
            "gpu": SANA.gpu,
        },
        "settings": settings,
        "timing": {
            "ready_s": round(ready_s, 2),
            "startup_s": None,  # container boot: read from the console timestamps
            "median_gen_s": round(statistics.median(real_latencies), 3) if real_latencies else None,
            "cached_skips": len(records) - len(real_latencies),
        },
        "candidates": records,
    }
    manifest_path = run_folder / "manifest.json"
    common.write_json(manifest_path, manifest)

    skipped = manifest["timing"]["cached_skips"]
    print(f"manifest -> {manifest_path}")
    print(f"{len(records)} candidates | median {manifest['timing']['median_gen_s']} s | {skipped} cache hits")
    return (manifest,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 5. Cost: fixed vs per-asset, projected to N = 1000

    The one number to set first: **the price your run actually paid per hour** (spot for a preemptible Endpoint — read it from the console or the spot-price API; `1.5484` is the regular `gpu-l40s-a` price the course measured on 2026-11-02). `calculate_cost` then splits fixed (`F = rate × ready_s`) from marginal (`c = rate × median latency`) and projects the cost per asset at N = 1, 10, 100 and 1000 as `c + F / N`.
    """)
    return


@app.cell
def _():
    # Regular gpu-l40s-a (course check 2026-11-02). The public spot-price API
    # (curl https://api.nebius.cloud/billing/v1alpha1/spot-price) quotes NO L40S spot
    # today (2026-11-30), so a preemptible L40S is expected to bill close to regular:
    # verify tomorrow in Billing -> Usage and adjust here if it differs - the cost cells
    # below are pure computation and re-run for free with the Endpoint stopped.
    PRICE_PER_HOUR = 1.5484
    return (PRICE_PER_HOUR,)


@app.cell
def _(PRICE_PER_HOUR, common, mo, records, ready_s):
    latencies = [r["latency_s"] for r in records if r["latency_s"] is not None]
    cost = common.calculate_cost(
        startup_s=0.0,  # console-measured; readiness is what the notebook can see
        ready_s=ready_s,
        latency_s=latencies,
        price_per_hour=PRICE_PER_HOUR,
        counts=(1, 10, 100, 1000),
    )
    n1000 = cost["projected_compute_usd_per_asset"]["1000"]

    mo.md(
        f"""
    | quantity | value |
    |---|---|
    | median time per asset | **{cost['marginal_compute_usd'] / (PRICE_PER_HOUR / 3600):.2f} s** |
    | marginal cost per asset `c` | ${cost['marginal_compute_usd']:.4f} |
    | fixed cost per run `F` | ${cost['fixed_run_usd']:.4f} |
    | projected per asset at N = 1000 | **${n1000:.4f}** |

    Homework answer (Q7): at N = 1000, one asset costs about **${n1000:.2f}** — the full set of answers
    is drafted in [hw1/README.md](README.md).
    """
    )
    return (n1000,)


@app.cell
def _(image_comparison, mo, run_folder):
    paths = sorted(run_folder.glob("*.png"))
    sheet = image_comparison(paths, height=380)
    mo.image(sheet)
    return (paths,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 6. Pick the chef (human casting)

    Review the sheet above against the brief's criteria: identity legibility (a face that survives reference-based edits), full body visible, expressiveness for the dance clips, style fit with future dish illustrations, clean render (no text, no artifacts).

    Then freeze the winner in the capstone repo:

    ```bash
    mkdir -p ~/coding/cuoco-factory/casting/anchor
    cp hw1/assets/open/<slug>-<hash>.png ~/coding/cuoco-factory/casting/anchor/anchor-open.png
    ```

    and note *why* in `casting/anchor/SELECTION.md`. The frontier leg (same ten prompts, `gpt-image-1`) runs from the capstone repo: `python casting/casting_frontier.py`.

    ## 7. Clean up

    - [ ] Endpoint stopped (or deleted) in the Nebius console — it bills while `RUNNING`
    - [ ] **Billing → Usage** checked the next day
    - [ ] Assets + manifest kept under `hw1/assets/` (they are the homework's evidence)
    """)
    return


if __name__ == "__main__":
    app.run()
