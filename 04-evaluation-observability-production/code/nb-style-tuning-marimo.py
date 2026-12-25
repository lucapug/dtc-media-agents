import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="4.2 · Style Tuning (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # Should we keep the style adapter? — marimo edition

    Marimo port of `nb-style-tuning.ipynb` (suffix `-marimo` to tell them apart).
    Follows the official notebook and [02-fine-tune-style.md](../02-fine-tune-style.md)
    section by section.

    Differences from the official `.ipynb`:

    - `run_name`, the cost policy (`max_cost_ratio`, our default: at most **+20%**
      rendering time) and the optional GPU quote are marimo fields instead of
      in-code constants. The default opens on the bundled comparison from one real
      Spot H100 Job — the whole notebook runs locally and **cost-free**.
    - The base/tuned pairs are composed with PIL and shown with `mo.image`; nothing
      is written outside your run folder.
    - The score sheet is unchanged: fill `yes`/`no` marks in the CSV this notebook
      prints, then rerun the decision cell (or just save — marimo reruns it).
    - The training recipe is **not** wired into the notebook: it lives in
      [02-fine-tune-style.md § Train and render on one Spot GPU](../02-fine-tune-style.md#train-and-render-on-one-spot-gpu)
      (`style_job.py submit` — do the `--dry-run` first; the real submit launches
      **one paid Spot H100 Job**). A completed run fetched under this run name takes
      precedence over the bundled comparison automatically.

    Run this notebook in `code/`, next to `style_gate.py`. Outputs go to
    `runs/04-evaluation-observability-production/<run_name>/`: the score sheet and
    `gate.json`.

    > 💸 **Cost.** Viewing, scoring and deciding on the bundled pairs bills nothing.
    > Money is spent only by the optional training Job outside this notebook.

    **You're done when**

    - you can name the gate's four checks (style improves, no brief regresses, at
      least one picture passes both, rendering stays within the policy) and say why
      the policy is set **before** looking at the pictures;
    - you can read the recorded verdict — uneven style gains, missing brief details
      (tripod legs, mitten cord), rendering **+29% against the 20% limit** — and
      say which check alone already settles it;
    - you can separate the three asset roles: twelve training pictures (study), the
      teapot reference (judging standard, held out), four held-out briefs (exam).
    """)


@app.cell
def _():
    import io
    import json
    import sys
    from pathlib import Path

    from PIL import Image, ImageOps

    NB_DIR = Path(__file__).parent
    MODULE = NB_DIR.parent
    STYLE_PACK = MODULE / "data" / "style"
    RUNS = MODULE.parent / "runs" / "04-evaluation-observability-production"
    sys.path.insert(0, str(NB_DIR))

    from style_gate import evaluate_style, find_comparison, prepare_scores, recorded_review

    return (
        Image,
        ImageOps,
        MODULE,
        NB_DIR,
        Path,
        RUNS,
        STYLE_PACK,
        evaluate_style,
        find_comparison,
        io,
        json,
        prepare_scores,
        recorded_review,
        sys,
    )


@app.cell
def _(NB_DIR, Path, STYLE_PACK):
    assert (NB_DIR / "style_gate.py").is_file(), "style_gate.py not found next to this notebook"
    assert (STYLE_PACK / "reference.png").is_file(), "missing ../data/style/reference.png"
    assert (STYLE_PACK / "heldout.json").is_file(), "missing ../data/style/heldout.json"
    assert (STYLE_PACK / "example-run" / "timings.json").is_file(), "missing the bundled example run"
    assert (STYLE_PACK / "train" / "metadata.jsonl").is_file(), "missing the training set"


@app.cell
def _(mo):
    run_name = mo.ui.text(value="style-01", label="run name")
    max_cost_ratio = mo.ui.number(
        start=1.0, stop=3.0, step=0.05, value=1.20, label="max rendering cost ratio (policy)"
    )
    gpu_quote = mo.ui.text(
        value="", label="optional GPU USD/hour quote (blank = skip dollar estimates)"
    )
    mo.hstack([run_name, max_cost_ratio])
    gpu_quote
    return gpu_quote, max_cost_ratio, run_name


@app.cell
def _(Path, RUNS, STYLE_PACK, find_comparison, json, mo, run_name):
    _rn = run_name.value.strip()
    if not _rn or Path(_rn).name != _rn or _rn in {".", ".."}:
        raise ValueError("Choose a single folder name for your run.")
    run_dir = RUNS / _rn
    cases = json.loads((STYLE_PACK / "heldout.json").read_text())
    bundled = STYLE_PACK / "example-run"
    reference_path = STYLE_PACK / "reference.png"
    evidence = find_comparison(run_dir, bundled)
    mo.md(f"Reading pictures from `{evidence.resolve()}`")
    return bundled, cases, evidence, reference_path, run_dir


@app.cell
def _(mo):
    mo.md("""
    ## 1. Look at the style reference

    The teapot shows the requested style. Look for bold, flat paper shapes with
    slightly irregular edges, in navy, rust and ochre on cream. Now imagine the order
    asks for a telescope on a three-legged tripod. We'd give the teapot a yes for
    style and a no for the brief. Use those two checks independently for each
    picture.
    """)


@app.cell
def _(Image, STYLE_PACK, cases, mo, reference_path):
    with Image.open(reference_path) as _reference:
        _reference.load()
        _ref_image = mo.image(src=str(reference_path), width=320)
    _train_count = len(list((STYLE_PACK / "train").glob("*.png")))
    _case_lines = "\n".join(f"- {c['id']} · seed {c['seed']}" for c in cases)
    mo.vstack(
        [
            _ref_image,
            mo.md(f"Training images: **{_train_count}** (the teapot is not among them).\n\nHeld-out briefs:\n\n{_case_lines}"),
        ]
    )


@app.cell
def _(mo):
    mo.md("""
    ## 2. Set the decision rule

    Choose your cost limit in the fields above before reviewing the outputs. We keep
    the adapter only when all three checks pass:

    - More of the held-out pictures match the reference style.
    - The adapter preserves every brief that the base model got right, and at least
      one tuned picture passes **both** style and brief. That picture would be
      usable for the new collection.
    - Generating the four pictures stays within the chosen cost ratio.

    Training is paid once. Rendering is paid again for every batch. Keep those
    numbers separate.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## 3. Check what training produced

    One Spot H100 trained the adapter in full precision on twelve illustrations.
    Then it rendered each held-out prompt twice with the same seed. The worker
    checks for a real change in the weights before rendering. The training log and
    saved weights let us check whether it learned an update. The pictures will tell
    us what that update did.

    For your own run, follow [Train and render on one Spot GPU](../02-fine-tune-style.md#train-and-render-on-one-spot-gpu),
    fetch its output with the same run name, and rerun the setup cell. Your local
    results take precedence over the bundled comparison.
    """)


@app.cell
def _(bundled, cases, evidence, mo, recorded_review, reference_path):
    review = recorded_review(evidence, bundled, cases, reference_path)
    if review:
        _steps = review["training_steps_with_logs"]
        _finite = _steps - review["steps_with_nonfinite_loss"]
        _updated = review["nonzero_lora_b_matrices"]
        _total = review["lora_b_matrices"]
        _out = mo.vstack(
            [
                mo.plain_text(f"Recorded H100 run {review['run']}"),
                mo.plain_text(f"{_finite}/{_steps} training steps had a finite loss."),
                mo.plain_text(f"{_updated}/{_total} adapter update matrices moved away from zero."),
            ]
        )
    else:
        _out = mo.plain_text("No recorded run evidence next to this comparison.")
    _out
    return (review,)


@app.cell
def _(mo):
    mo.md("""
    ## 4. Read the brief and inspect each pair

    Compare the base model on the left with the same model using the adapter on the
    right. First check the details the order requires. Then compare the shapes and
    palette with the teapot. The recorded example includes observations below each
    pair. You can open the original PNGs from the folder printed in setup for a
    closer look.
    """)


@app.cell
def _(Image, ImageOps, cases, evidence, io, mo, review):
    _slides = []
    for _case in cases:
        _key = _case["id"]
        _head = mo.md(
            f"### {_key.replace('-', ' ').title()} · seed {_case['seed']}\n\n{_case['prompt']}"
        )
        _files = [evidence / version / f"{_key}.png" for version in ("base", "tuned")]
        if all(_path.is_file() for _path in _files):
            _pair = Image.new("RGB", (1032, 512), "white")
            for _x, _path in zip((0, 520), _files, strict=True):
                with Image.open(_path) as _picture:
                    _pair.paste(ImageOps.contain(_picture, (512, 512)), (_x, 0))
            # JPEG, not PNG: marimo's static export silently drops a cell's whole
            # output once its size crosses a cap; four PNG pairs can cross it,
            # especially from a fetched run with larger renders.
            _buf = io.BytesIO()
            _pair.save(_buf, format="JPEG", quality=85)
            _slide = [
                _head,
                mo.image(src=_buf.getvalue(), width=860),
                mo.plain_text("Left: Base model · Right: With the adapter"),
            ]
            if review:
                _slide.append(mo.plain_text("What to look for: " + review["pair_notes"][_key]))
            _slides.append(mo.vstack(_slide))
        else:
            _slides.append(mo.vstack([_head, mo.plain_text("Awaiting the base/tuned pair.")]))
    mo.vstack(_slides)


@app.cell
def _(mo):
    mo.md("""
    If you want to score the pictures, open the CSV below. Each row has four marks
    for the base and tuned pictures, covering style and brief. Enter `yes` or `no`
    for each one and save the file. Leave unreviewed pictures blank. Your marks
    belong to this particular comparison and reference.

    You can also run the decision cell now. If the measured rendering cost already
    exceeds the limit, that alone is enough to keep the base model. When the cost
    fits and the pictures differ, the notebook needs your visual scores to decide.
    """)


@app.cell
def _(cases, evidence, mo, prepare_scores, reference_path, run_dir):
    scores_path = prepare_scores(run_dir, cases, evidence, reference_path)
    if scores_path:
        _out = mo.md(f"Your score sheet: `{scores_path.resolve()}`")
    else:
        _out = mo.plain_text("Continue to the decision cell.")
    _out
    return (scores_path,)


@app.cell
def _(mo):
    mo.md("""
    ## 5. Choose the production model

    Compare the time spent rendering the same four requests after warm-up. Since
    both sets ran on the same GPU at the same rate, the ratio also compares their
    rendering cost. Training was a one-time expense. GPU startup and warm-up are
    outside these rendering measurements.
    """)


@app.cell
def _(
    cases,
    evaluate_style,
    evidence,
    gpu_quote,
    json,
    max_cost_ratio,
    mo,
    reference_path,
    review,
    run_dir,
    scores_path,
):
    _quote = gpu_quote.value.strip()
    gpu_usd_per_hour = float(_quote) if _quote else None
    report = evaluate_style(
        run_dir,
        cases,
        max_cost_ratio.value,
        gpu_usd_per_hour,
        evidence=evidence,
        reference=reference_path,
    )
    gate_path = run_dir / "gate.json"
    gate_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

    if "render_cost_ratio" in report:
        _ratio = report["render_cost_ratio"]
        print(f"Base: {report['base_seconds']:.3f} s to render {len(cases)} pictures")
        print(f"With the adapter: {report['tuned_seconds']:.3f} s")
        print(f"Rendering cost: {_ratio:.3f}× base (limit {max_cost_ratio.value:.2f}×)")
        print(f"Change in rendering time: {_ratio - 1:+.1%} (allowed up to {max_cost_ratio.value - 1:+.0%})")
        print(f"One-time training: {report['train_seconds']:.1f} s")
        if "estimated_gpu_usd" in report:
            print("Estimated GPU dollars by stage:", report["estimated_gpu_usd"])
    if "yes_counts" in report:
        _counts = report["yes_counts"]
        print(f"Style matches: {_counts['base_style']} base, {_counts['tuned_style']} tuned")
        print(f"Briefs satisfied: {_counts['base_brief']} base, {_counts['tuned_brief']} tuned")
        print("Pictures passing both checks:", report["usable_pictures"])
        print("Previously satisfied briefs lost:", report["lost_briefs"])
    if review:
        print(review["visual_summary"])
    if report["decision"] == "reject":
        print("Decision: keep the base model.")
        if "reason" in report:
            print(report["reason"])
        else:
            print("Failed checks:", [key for key, passed in report["checks"].items() if not passed])
    elif report["decision"] == "keep":
        print("Decision: use the adapter. All release checks passed.")
    else:
        print("Decision pending:", report["missing"][0])
        if scores_path:
            print("Complete the score sheet and rerun this cell.")
        else:
            print("Check the run files in step 3.")
    print("Saved", gate_path.resolve())
    return (report,)


@app.cell
def _(mo):
    mo.md("""
    What changed in a picture the client cares about? Does that change earn the
    extra cost on the next batch? Use a visible detail from the pairs and the
    measured rendering times to explain your choice.
    """)


if __name__ == "__main__":
    app.run()
