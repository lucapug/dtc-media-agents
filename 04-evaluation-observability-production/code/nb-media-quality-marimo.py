import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="4.1 · Media Quality (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 4.1 · Would you trust this picture judge? — marimo edition

    Marimo port of `nb-media-quality.ipynb` (suffix `-marimo` to tell them apart). Follows
    the official notebook and [01-evaluating-media-quality.md](../01-evaluating-media-quality.md)
    section by section.

    Differences from the official `.ipynb`:

    - `run_name`, the optional Homework 3 summary path and the fresh-judge switch are
      marimo fields instead of in-code constants. The default run is local and
      **cost-free**: it labels five saved golden pictures, reveals the filmed
      checkpoint, and measures the pass rate on five different sample pictures from
      their recorded reviews.
    - `input()` prompting (`label_now`) is replaced by a marimo form: one dropdown per
      check (`PASS` / `RETRY`, blank = undecided) plus a note field per picture, and a
      **Save labels to CSV** button. Your labels land in the same `labels.csv` and
      survive reopening.
    - A `Fresh judge` switch guards the paid cell (it sends reference, candidate and
      brief to the pinned vision model — up to **ten paid Token Factory calls** with
      the included data; each valid result is cached). Offline the cell only reads
      cached scores, so `marimo export html` stays safe.

    Run this notebook in `code/`, next to `media_quality.py`. Outputs go to
    `runs/04-evaluation-observability-production/<run_name>/`: `labels.csv` and
    `evals.json`.

    > 💸 **Cost.** The default walkthrough bills nothing. The fresh-judge switch makes
    > paid calls against `NEBIUS_API_KEY` (Module 2's `code/.env`, or the environment)
    > — keep it OFF for a free session.

    **You're done when**

    - you can state the three separate checks (original brief, content, reference
      style) and why the style check ignores the brief's style words;
    - you can name both disagreement kinds and which one is expensive
      (human RETRY / judge PASS ships a faulty picture);
    - you can explain the difference between the **agreement rate** (it measures the
      judge: matches ÷ pictures both actually scored) and the **pass rate** (it
      measures the run: passes ÷ reviewed pictures in the sample).
    """)


@app.cell
def _():
    import io
    import json
    import os
    import sys
    from pathlib import Path

    from PIL import Image

    NB_DIR = Path(__file__).parent
    MODULE = NB_DIR.parent
    DATA = MODULE / "data"
    RUNS = MODULE.parent / "runs" / "04-evaluation-observability-production"
    sys.path.insert(0, str(NB_DIR))

    import media_quality as quality

    return DATA, Image, MODULE, NB_DIR, Path, RUNS, io, json, os, quality, sys


@app.cell
def _(DATA, MODULE, NB_DIR):
    assert (NB_DIR / "media_quality.py").is_file(), "media_quality.py not found next to this notebook"
    assert (DATA / "quality" / "briefs.csv").is_file(), "run from code/, the guide's Setup: ../data/quality/briefs.csv"
    assert (DATA / "style" / "reference.png").is_file(), "missing ../data/style/reference.png"
    assert (DATA / "quality" / "images").is_dir(), "missing the bundled golden/sample pictures"


@app.cell
def _(mo):
    run_name = mo.ui.text(value="quality-baseline-01", label="run name", full_width=False)
    live_reviews = mo.ui.switch(
        value=False,
        label="Fresh judge — paid Token Factory calls (up to ten with the included data)",
    )
    homework_path = mo.ui.text(
        value="", label="optional Homework 3 summary.json (blank = skip)", full_width=True
    )
    mo.hstack([run_name, homework_path])
    live_reviews
    return homework_path, live_reviews, run_name


@app.cell
def _(DATA, Path, RUNS, mo, quality, run_name):
    _rn = run_name.value.strip()
    if not _rn or Path(_rn).name != _rn or _rn in {".", ".."}:
        raise ValueError("Choose a single folder name for your run.")
    data = DATA / "quality"
    reference = DATA / "style" / "reference.png"
    output = RUNS / _rn
    run_id = _rn
    golden_and_sample = quality.read_briefs(data / "briefs.csv")
    golden = [r for r in golden_and_sample if r["split"] == "golden"]
    sample = [r for r in golden_and_sample if r["split"] == "sample"]
    labels_file = output / "labels.csv"
    labels = quality.read_labels(labels_file, golden, reference)
    mo.md(
        f"**{len(golden)}** fixed pictures to label. **{len(sample)}** different pictures "
        f"for the baseline. Run folder: `{output}`"
    )
    return (
        data,
        golden,
        golden_and_sample,
        labels,
        labels_file,
        output,
        reference,
        run_id,
        sample,
    )


@app.cell
def _(mo):
    mo.md("""
    ## 1. Decide what counts as a pass

    **Original brief.** Make the same decision the filmed batch judge was asked to
    make. Give a PASS when every **Must show** item is clearly visible and nothing
    under **Must not show** appears. Otherwise give a RETRY and note the visible
    problem. Judge each picture against those lines before looking at any saved
    verdict. The cut-paper reference is a later request.

    **Content.** Does the picture show the requested object and scene and avoid the
    listed exclusions? Ignore the brief's art direction, including "warm, vibrant
    colors" and "children's-book art style." Zoom in when a detail is too small to
    identify.

    **Reference style.** A client now wants cut-paper shapes and a small palette like
    the reference below. Compare shapes, colors and texture only to this reference.
    Ignore its subject and the style words in the brief. This is a new art direction.
    A picture can meet its original brief and miss this new target.
    """)


@app.cell
def _(Image, io, mo, reference):
    # Thumbnails, not file paths: marimo's static export silently drops a cell's
    # whole output once its size crosses a cap (~3 MB did, one image does not).
    with Image.open(reference) as _im:
        _im.thumbnail((280, 280))
        _buf = io.BytesIO()
        _im.convert("RGB").save(_buf, format="JPEG", quality=90)
    mo.image(src=_buf.getvalue(), width=280)


@app.cell
def _(Image, golden, io, labels, mo):
    _blocks = []
    label_fields = {}
    for _row in golden:
        _key = _row["id"]
        _fields = {}
        for _name in ("original_brief", "content", "style"):
            _fields[_name] = mo.ui.dropdown(
                options=["", "PASS", "RETRY"],
                value=labels[_key][_name],
                label=_name,
            )
        _note = mo.ui.text(value=labels[_key].get("note", ""), label="note", full_width=True)
        label_fields[_key] = {**_fields, "note": _note}
        with Image.open(_row["image"]) as _im:
            _im.thumbnail((512, 512))
            _buf = io.BytesIO()
            _im.convert("RGB").save(_buf, format="JPEG", quality=88)
        _blocks.append(
            mo.vstack(
                [
                    mo.md(f"**{_key}**"),
                    mo.plain_text(_row["brief"]),
                    mo.image(src=_buf.getvalue(), width=512),
                    mo.hstack(list(_fields.values()), widths="equal"),
                    _note,
                ]
            )
        )
    save_labels = mo.ui.run_button(label="💾 Save labels to CSV", kind="success")
    mo.vstack([*_blocks, save_labels])
    return label_fields, save_labels


@app.cell
def _(golden, label_fields, labels_file, mo, quality, reference, save_labels):
    # Each save merges the form onto the latest CSV on disk, so repeated saves
    # never lose an earlier verdict (the in-memory dict can be stale).
    _status = "not saved yet — set your verdicts above, then press Save"
    if save_labels.value:
        to_save = quality.read_labels(labels_file, golden, reference)
        for _key, _fields in label_fields.items():
            for _name in ("original_brief", "content", "style"):
                _choice = _fields[_name].value
                if _choice:
                    if _choice not in quality.VERDICTS:
                        raise ValueError("Enter PASS or RETRY, then save again.")
                    to_save[_key][_name] = _choice
            _note = _fields["note"].value.strip()
            if _note:
                to_save[_key]["note"] = _note
        quality.write_labels(labels_file, to_save)
        _status = f"saved to `{labels_file.resolve()}`"
    mo.md(f"**Labels**: {_status}")
    return


@app.cell
def _(mo):
    mo.md("""
    ## 3. Reveal the judge

    Compare your original-brief decision to the filmed checkpoint: you both used the
    **Must show / Must not show** rule. Review a disagreement at full size. The
    earlier judge scored a different rubric; its verdict is included to show how the
    decision changed for the same PNG. A verdict stays hidden until its picture has
    your original-brief label.
    """)


@app.cell
def _(data, golden, labels_file, mo, quality, reference, save_labels):
    saved_labels = quality.read_labels(labels_file, golden, reference)
    earlier, golden_source = quality.recorded_reviews(data / "golden-reviews.json", golden)
    checkpoint, checkpoint_source = quality.recorded_reviews(data / "checkpoint-reviews.json", golden)
    labelled = [r for r in golden if saved_labels[r["id"]]["original_brief"]]
    _lines = [f"Revealing {len(labelled)} of {len(golden)} historical comparisons."]
    for _row in labelled:
        _key = _row["id"]
        _old = earlier.get(_key, {})
        _later = checkpoint.get(_key, {})
        _lines.append(
            f"{_key} | your original brief: {saved_labels[_key]['original_brief']} "
            f"| checkpoint: {_later.get('overall', 'unscored')} "
            f"| earlier scored rubric: {_old.get('overall', 'unscored')}"
        )
        if _later.get("reasons"):
            _lines.append("    " + _later["reasons"][0])
    mo.vstack([mo.plain_text(line) for line in _lines])
    return (
        checkpoint,
        checkpoint_source,
        earlier,
        golden_source,
        labelled,
        saved_labels,
    )


@app.cell
def _(checkpoint, checkpoint_source, mo, quality, saved_labels):
    def show_agreement(name, reviews, field, judge_field=None):
        result = quality.agreement(saved_labels, reviews, field, judge_field)
        print(name, quality.display_metric(result, "matched", "paired", "agreement"),
              f"| {result['paired']} of {result['golden_size']} pictures compared")
        print("Human PASS / judge RETRY:", result["human_pass_judge_retry"],
              "| human RETRY / judge PASS:", result["human_retry_judge_pass"])
        return result

    if checkpoint_source and checkpoint_source.get("decision_rule") != quality.CHECKPOINT_RULE:
        raise ValueError("These checkpoint reviews use a different decision rule from the original-brief labels.")
    checkpoint_check = show_agreement("Original brief, human vs. checkpoint:", checkpoint, "original_brief", "overall")
    mo.md("""
    The checkpoint agreement measures how often you and this judge made the same
    decision on the labelled pictures. A human PASS and judge RETRY may trigger an
    unnecessary redraw; a human RETRY and judge PASS may let a faulty picture
    through. The fresh-judge section measures agreement on the separate content and
    reference-style checks.
    """)
    return checkpoint_check, show_agreement


@app.cell
def _(mo):
    mo.md("""
    ## 4. Measure the pass rate on a separate sample

    The next five orders come from the all-25 Job in the filmed batch-size
    comparison. Its saved verdicts measure the original brief. **Agreement** counts
    matches with a human. **Pass rate** counts judge passes among reviewed pictures.
    Queued or unreviewed orders never enter that denominator.
    """)


@app.cell
def _(data, mo, quality, sample):
    old_sample, sample_source = quality.recorded_reviews(data / "sample-reviews.json", sample)
    baseline = quality.pass_rate(sample, old_sample, "overall")
    mo.vstack(
        [
            mo.plain_text("Sample IDs: " + ", ".join(r["id"] for r in sample)),
            mo.plain_text(
                "Original brief: "
                + quality.display_metric(baseline, "passed", "reviewed", "pass_rate")
                + f" | {baseline['reviewed']} of {len(sample)} reviewed"
            ),
        ]
    )
    return baseline, old_sample, sample_source


@app.cell
def _(mo):
    mo.md("""
    ## 5. Optional · score the new reference style

    Flip the **Fresh judge** switch in the fields above with `NEBIUS_API_KEY`
    available. This sends both images and the brief to the named vision model for
    each uncached example (up to ten paid calls with the included data). Each valid
    result is saved. The next offline replay reads those scores. A missing review,
    or an unlabelled picture, stays unscored. To evaluate the original art direction
    instead, choose an exemplar for it and start a new run name.
    """)


@app.cell
def _(
    MODULE,
    golden_and_sample,
    live_reviews,
    mo,
    os,
    output,
    quality,
    reference,
    sample,
    show_agreement,
    sys,
):
    if live_reviews.value:
        from dotenv import load_dotenv

        load_dotenv(MODULE.parent / "02-multi-agent-media-workflows" / "code" / ".env")
        if not os.environ.get("NEBIUS_API_KEY"):
            mo.stop(
                True,
                mo.md(
                    "⛔ `NEBIUS_API_KEY` is not set. Add it to Module 2's `code/.env` "
                    "or the environment, then flip the switch again."
                ),
            )
        import nebius.base.tls_certificates as _tls

        try:
            _tls.get_system_certificates()
        except RuntimeError as e:
            mo.stop(
                True,
                mo.md(
                    f"⛔ Nebius SDK certificates not resolvable: {e} — interpreter: "
                    f"{sys.executable}. Select the course venv and reload."
                ),
            )
    fresh = quality.reference_reviews(
        golden_and_sample, reference, output / "reviews", live=live_reviews.value
    )
    fresh_agreement = {
        _field: show_agreement(f"Reference-aware judge, {_field}:", fresh, _field)
        for _field in ("content", "style")
    }
    fresh_baseline = {
        _field: quality.pass_rate(sample, fresh, _field)
        for _field in ("content", "style", "overall")
    }
    for _field, _result in fresh_baseline.items():
        print(_field, quality.display_metric(_result, "passed", "reviewed", "pass_rate"))
    return fresh_agreement, fresh_baseline


@app.cell
def _(mo):
    mo.md("""
    ## 6. Save the evidence

    For Homework 3 you can also point the **summary.json** field above at your own
    file. That adds the rate among the illustrations you actually reviewed. In 4.4,
    use the agreement for the **same judge and rubric** when documenting its
    limitations. The five-picture sample cannot establish quality across a different
    production run.
    """)


@app.cell
def _(
    baseline,
    checkpoint_check,
    checkpoint_source,
    fresh_agreement,
    fresh_baseline,
    golden,
    golden_source,
    homework_path,
    json,
    mo,
    output,
    Path,
    quality,
    reference,
    run_id,
    sample,
    sample_source,
):
    report = {
        "run_id": run_id,
        "golden_ids": [r["id"] for r in golden],
        "sample_ids": [r["id"] for r in sample],
        "earlier_scored_rubric": {"source": golden_source},
        "filmed_checkpoint": {"source": checkpoint_source, "original_brief_agreement": checkpoint_check},
        "historical_sample": {"source": sample_source, "whole_brief_baseline": baseline},
        "reference_review": {
            "judge_model": quality.MODEL,
            "rubric": quality.RUBRIC,
            "reference_sha256": quality.digest(reference.read_bytes()),
            "golden_agreement": fresh_agreement,
            "sample_baseline": fresh_baseline,
        },
    }
    _homework = homework_path.value.strip()
    if _homework:
        report["homework_original_brief"] = quality.homework_counts(Path(_homework))
    report_file = output / "evals.json"
    report_file.write_text(json.dumps(report, indent=2) + "\n")
    mo.md(f"Saved `{output / 'labels.csv'}` and `{report_file.resolve()}`")
    return


if __name__ == "__main__":
    app.run()
