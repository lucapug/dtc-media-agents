import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="4.4 · Production Readiness (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 4.4 · Production Readiness and Go/No-Go — marimo edition

    Marimo port of `nb-production-readiness.ipynb` (suffix `-marimo` to tell them apart). Follows
    the official notebook and [04-production-readiness.md](../04-production-readiness.md)
    section by section.

    You decide whether to ship from evidence in the run, and you write the decision down so you
    can defend it. In this notebook you check the run against a per-run SLO, scan it for secrets,
    collect the evidence for the five-row readiness review, and apply the go/no-go rule.

    Differences from the official `.ipynb`:

    - The run folder is a marimo field instead of an in-code constant, and so is the SLO
      targets file (blank: `code/slo.yaml`), so a run can be checked against its own targets.
    - The readiness rows of section 9 (status, owner, date) are fields instead of a dict in
      code. The values shown are the reference run's.
    - What the official notebook `print`s is shown as text blocks; `slo.md` and `licences.md`
      are rendered as markdown, as in the official notebook.

    **No GPU, no Devlab and no MLflow are needed.** The SLO check uses `trace_metrics.json`
    from lesson 4.3 when it exists, and the run's `summary.json` otherwise. Nothing here bills
    anything.
    """)


@app.cell
def _():
    import contextlib
    import io
    import os
    import shutil
    import sys
    from collections import Counter
    from pathlib import Path

    NB_DIR = Path(__file__).parent
    sys.path.insert(0, str(NB_DIR))

    import runfolder
    import scan_secrets
    import slo

    def capture(fn, *args):
        """Run `fn(*args)` with its printed output captured: (return value, text)."""
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = fn(*args)
        return code, buffer.getvalue()

    return Counter, NB_DIR, Path, capture, os, runfolder, scan_secrets, shutil, slo


@app.cell
def _(NB_DIR, Path, mo, os):
    # Your Module 3 run folder (bucket files copied in), or M4_RUN; the default is a small fixture.
    run_field = mo.ui.text(
        value=os.environ.get("M4_RUN") or "../data/m3-fake",
        label="Module 3 run folder",
        full_width=True,
    )
    # Optional: your own targets, e.g. runs/04-evaluation-observability-production/<run_id>/slo.yaml.
    slo_field = mo.ui.text(value="", label="SLO targets file (blank: code/slo.yaml)", full_width=True)
    mo.vstack([run_field, slo_field])
    return run_field, slo_field


@app.cell
def _(NB_DIR, Path, mo, run_field, runfolder, slo_field):
    _path = Path(run_field.value.strip() or "../data/m3-fake").expanduser()
    RUN = (_path if _path.is_absolute() else NB_DIR / _path).resolve()
    run = runfolder.load(RUN)
    OUT = runfolder.out_dir(run.run_id)  # your lesson outputs
    CODE = NB_DIR
    _slo = Path(slo_field.value.strip() or CODE / "slo.yaml").expanduser()
    SLO = (_slo if _slo.is_absolute() else NB_DIR / _slo).resolve()
    mo.plain_text(f"{run.run_id} | fake run: {run.fake} | outputs: {OUT}")
    return CODE, OUT, RUN, SLO, run


@app.cell
def _(mo):
    mo.md("""
    ## 1. Per-run SLO

    Three targets: success rate, p95 time per asset, cost per accepted asset. Each has a reason.
    Edit `slo.yaml` to set your own; a target with no reason behind it is a guess.
    """)


@app.cell
def _(CODE, mo):
    mo.plain_text((CODE / "slo.yaml").read_text())


@app.cell
def _(mo):
    mo.md("""
    ## 2. Pass/fail check against the targets

    `slo.py --check` prints the table, writes it into `slo.md`, and exits with 1 when a target is
    missed, so a script or CI job can stop on it. The fixture misses two targets on purpose, and
    the course's reference run misses two as well. A failing check is the most useful result to
    look at.
    """)


@app.cell
def _(OUT, RUN, SLO, capture, mo, scan_secrets, slo):
    _scan_code, _scan_log = capture(scan_secrets.main, ["--run", str(RUN)])  # first, so slo.md has the secrets evidence (section 5)
    _code, _log = capture(slo.main, ["--check", "--run", str(RUN), "--slo", str(SLO)])
    slo_passed = _code == 0
    mo.vstack(
        [
            mo.plain_text(_scan_log.rstrip("\n")),
            mo.plain_text(_log.rstrip("\n") + f"\nexit code: {_code}"),
            mo.md((OUT / "slo.md").read_text()),
        ]
    )
    return (slo_passed,)


@app.cell
def _(mo):
    mo.md("""
    ## 3. Interruption recovery

    Does a stopped run resume without redoing finished work? The evidence is lesson 3.2's resume
    proof in `summary.json`: nothing redrawn (`regenerated_count` = 0) after a run that really was
    stopped.
    """)


@app.cell
def _(mo, run, slo):
    mo.plain_text("{}\nRow 1: {} {}".format(
        {k: run.summary_json.get(k) for k in ("completed_before_interruption", "regenerated_count")},
        *slo.recovery_evidence(run.summary_json),
    ))
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 4. Safety

    What stops an unsafe or off-brand asset from shipping? Name the check that runs before
    delivery (in Module 3: the lesson 2.4 judge) and say what happens to a blocked asset. Here is
    what the judge let through:
    """)


@app.cell
def _(Counter, mo, run):
    statuses = Counter(run.item(rid).get("status") for rid in run.records())
    mo.plain_text("\n".join(f"{status:<12}{n}" for status, n in statuses.most_common()))
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 5. Permissions

    Can a tool or a bug overspend or leak? Three pieces of evidence: a spending cap is set (at
    least a Job timeout; lesson 3.4 adds a budget, deadline and pass-rate floor), keys scoped to
    what they need, and a clean secrets scan of the run folder.
    The scan never prints a matched value.
    """)


@app.cell
def _(OUT, mo):
    mo.plain_text((OUT / "secrets_scan.json").read_text())  # written by scan_secrets.py in section 2


@app.cell
def _(mo):
    mo.md("""
    ## 6. Model licences

    May we use each model for this purpose? `licences.md` has one line per course model, read from
    the model cards on a stated date and rated against this course's purpose: research and
    education, not commercial use. Add a row for every model your capstone adds.
    """)


@app.cell
def _(CODE, mo):
    mo.md((CODE / "licences.md").read_text())


@app.cell
def _(mo):
    mo.md("""
    ## 7. AI-content marking

    Are outputs marked as AI-generated? Under the EU AI Act (Article 50), generated images, audio
    and video must be marked or disclosed. None of the course models marks its output for you, so
    say how your pipeline does it: metadata, a visible label, a watermark, or disclosure text
    next to the asset.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## 8. Readiness checklist

    Copy the template next to your outputs and fill it in: five rows, each green or red, each with
    evidence, and an owner and a date for every red row. `examples/m3-reference-run/` has a
    filled one for the course's reference run, a real Module 3 run.
    """)


@app.cell
def _(CODE, OUT, mo, shutil):
    OUT.mkdir(parents=True, exist_ok=True)
    for _name in ["readiness.md", "capstone_brief.md"]:
        if not (OUT / _name).exists():
            shutil.copy(CODE / _name, OUT / _name)
    mo.plain_text("Fill in: " + str(OUT / "readiness.md"))
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 9. Go/no-go decision

    The rule: **go** if the SLO passes and no row is red. **Go with conditions** if the SLO
    passes and every red row has an owner and a date. Otherwise **no-go**. Set your rows with the
    fields below (the values shown are the reference run's).
    """)


@app.cell
def _(mo):
    """The five readiness rows: status, and for a red row an owner and a date (reference run's values)."""
    ROW_NAMES = ["Interruption recovery", "Safety", "Permissions", "Model licences", "AI-content marking"]
    status_fields = {
        name: mo.ui.dropdown(
            options=["green", "red"],
            value="red" if name == "AI-content marking" else "green",
            label=f"{i + 1}. {name}",
            full_width=False,
        )
        for i, name in enumerate(ROW_NAMES)
    }
    owner_field = mo.ui.text(value="me", label="owner (of every red row)", full_width=False)
    date_field = mo.ui.text(value="2026-12-18", label="date (of every red row)", full_width=False)
    mo.vstack([*status_fields.values(), mo.hstack([owner_field, date_field])])
    return ROW_NAMES, date_field, owner_field, status_fields


@app.cell
def _(ROW_NAMES, date_field, mo, owner_field, status_fields, slo_passed):
    rows = {name: {"status": status_fields[name].value} for name in ROW_NAMES}
    for name in ROW_NAMES:
        if rows[name]["status"] != "green":
            rows[name].update(owner=owner_field.value.strip(), date=date_field.value.strip())


    def decide(slo_passed, rows):
        red = [name for name, row in rows.items() if row["status"] != "green"]
        if not slo_passed:
            return "no-go", "the SLO failed: fix the run, or change the target and say why"
        if not red:
            return "go", "the SLO passed and every row is green"
        if all(rows[n].get("owner") and rows[n].get("date") for n in red):
            return "go with conditions", "red rows, each with an owner and a date: " + ", ".join(red)
        return "no-go", "red rows without an owner or a date: " + ", ".join(red)


    decision, reason = decide(slo_passed, rows)
    mo.plain_text(f"Decision: {decision.upper()} ({reason})")
    return ()


@app.cell
def _(mo):
    mo.md("""
    For the reference run this is **no-go**: the judge accepted none of the 25 pictures (each has
    a painted signature), 97% of the cost was start-up and model load, and outputs are not marked
    as AI-generated yet. That is a good result: the check did its job before anything shipped.
    Write your decision and its reason under "Go / no-go decision" in `slo.md`, and the same
    decision on the last line of `readiness.md`.

    ## Practice: readiness checklist and capstone brief

    1. Point `RUN` at your own run, set your targets in `slo.yaml`, and run this notebook again.
    2. Fill in `readiness.md` and write your decision in `slo.md` and on its last line.
    3. Fill in `capstone_brief.md` (one page) and add it to your capstone. Reviewers score
       evaluation, reliability, and observability and SLO from it.
    """)


if __name__ == "__main__":
    app.run()
