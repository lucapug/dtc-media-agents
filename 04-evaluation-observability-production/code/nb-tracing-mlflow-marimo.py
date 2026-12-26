import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="4.3 · Tracing Runs with MLflow (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 4.3 · Tracing Runs with MLflow — marimo edition

    Marimo port of `nb-tracing-mlflow.ipynb` (suffix `-marimo` to tell them apart). Follows
    the official notebook and [03-tracing-mlflow.md](../03-tracing-mlflow.md) section by
    section.

    A Module 3 run leaves pictures, worker timings, judge reviews and a summary in several
    files. Three questions are hard to answer from them: what happened to one picture, where
    the time went, and where the money went. A trace viewer answers all three. In this
    notebook you load a finished run folder into **your own MLflow** as traces, look inside
    one record, and compute three numbers from the traces: success rate, p95 time per asset
    and cost per accepted asset.

    Differences from the official `.ipynb`:

    - The run folder, the MLflow address and token, the record to open, and the live-judge
      switch are marimo fields instead of in-code constants and `input()` prompts. The
      address and the token come from the environment, else from
      `~/.config/media-course/mlflow.env` (written by `mlflow_devlab.sh up`), else from the
      fields; nothing here writes that file. A token typed in its field lives in the page,
      not on disk.
    - What the official notebook `print`s is shown as text blocks, so `marimo export html`
      keeps it.

    **Before you start.** Your MLflow is running: either your MLflow Devlab
    (`mlflow_devlab.sh up`) or `uv run --extra tracing mlflow server --port 5000` on your
    laptop. On a Mac, port 5000 is often taken by the AirPlay receiver: start MLflow on
    another port and put that address in the field. Nothing here uses a GPU.

    > 💸 **Cost.** Loading a run and computing the three numbers bill nothing. The
    > **Judge live** switch makes paid calls (a fraction of a cent) and may add reviews to
    > your run folder — keep it OFF for a free session.

    **You're done when**

    - you can read one trace top to bottom: text, image, judge, and say why it cost what
      it did;
    - you can say which of the three numbers the judge's verdicts decide and which the
      worker's timings decide;
    - you have `trace_metrics.json` for your run: lesson 4.4 checks it against your SLO.
    """)


@app.cell
def _():
    import contextlib
    import io
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    os.environ.setdefault("MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "false")  # feedback needs saved traces
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # MLflow's tips for coding agents

    NB_DIR = Path(__file__).parent
    sys.path.insert(0, str(NB_DIR))

    # Address and token: from the environment, else from your private env file, else the fields below.
    ENV = Path.home() / ".config" / "media-course" / "mlflow.env"
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.startswith("MLFLOW_") and value:
                os.environ.setdefault(key, value)

    import runfolder
    import trace_metrics
    import trace_run

    def capture(fn, *args):
        """Run `fn(*args)` with its printed output captured: (return value, text)."""
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = fn(*args)
        return code, buffer.getvalue()

    return ENV, NB_DIR, Path, capture, io, json, os, runfolder, subprocess, sys, trace_metrics, trace_run


@app.cell
def _(Path, mo, os, runfolder, trace_run):
    # Your Module 3 run folder (bucket files copied in), or M4_RUN; the default is a small fixture.
    run_field = mo.ui.text(
        value=os.environ.get("M4_RUN") or "../data/m3-fake",
        label="Module 3 run folder",
        full_width=True,
    )
    uri_field = mo.ui.text(
        value=os.environ.get("MLFLOW_TRACKING_URI") or trace_run.DEFAULT_URI,
        label="MLflow address",
        full_width=False,
    )
    token_field = mo.ui.text(
        value="",
        kind="password",
        label="MLflow token (blank if your MLflow has none)",
        full_width=False,
    )
    mo.vstack([run_field, mo.hstack([uri_field, token_field])])
    return run_field, token_field, uri_field


@app.cell
def _(NB_DIR, Path, mo, os, run_field, token_field, uri_field):
    _path = Path(run_field.value.strip() or "../data/m3-fake").expanduser()
    RUN = (_path if _path.is_absolute() else NB_DIR / _path).resolve()
    os.environ["MLFLOW_TRACKING_URI"] = uri_field.value.strip() or "http://127.0.0.1:5000"
    if token_field.value.strip():
        os.environ["MLFLOW_TRACKING_TOKEN"] = token_field.value.strip()
    mo.plain_text(
        f"Run folder: {RUN}\n"
        f"MLflow: {os.environ['MLFLOW_TRACKING_URI']} | token: "
        f"{'set' if os.environ.get('MLFLOW_TRACKING_TOKEN') else 'none'}"
    )
    return RUN, ()


@app.cell
def _(mo):
    mo.md("""
    ## 1. Connect

    If this cell fails, check the address and the token, and that your MLflow Devlab is `RUNNING`.
    """)


@app.cell
def _(mo, os, trace_run):
    import warnings

    import mlflow
    import pandas as pd

    warnings.filterwarnings("ignore", message="IProgress not found")  # no progress bars needed
    trace_run.tracking_uri()
    mlflow.tracing.disable_notebook_display()  # the inline trace widget cannot pass your MLflow's token check
    mo.plain_text(f"Experiments in your MLflow: {[e.name for e in mlflow.search_experiments()]}")
    return mlflow, pd


@app.cell
def _(mo):
    mo.md("""
    ## 2. The raw run folder

    This is a Module 3 run: per Job group, the pictures and the worker's `metrics_batch.json`, plus the
    judge's reviews and `summary.json`. `runfolder.load` turns each picture into three steps (text,
    image, judge), timed from the worker's metrics. The default `RUN` is a small fixture with made-up
    numbers (`fake=True`); put your own run folder in the first cell.
    """)


@app.cell
def _(RUN, mo, pd, runfolder):
    run = runfolder.load(RUN)
    cols = ["record_id", "name", "attempt", "status", "verdict", "t_gen_s", "cost_usd"]
    mo.vstack(
        [
            mo.plain_text(
                f"{run.run_id}: {len(run.records())} pictures, {len(run.events)} steps, fake={run.fake}"
            ),
            pd.DataFrame(run.events)[cols].head(12),
        ]
    )
    return (run,)


@app.cell
def _(mo):
    mo.md("""
    ### Prices and assumptions

    Step costs use the rates your run's `summary.json` recorded (lessons 3.2 and 3.3 record them),
    and `code/prices.yaml` for the rest. If yours records none (a Homework 3 `summary.json` may
    not), put the rates you used in Module 3 in `prices.yaml` before you load your own run.
    """)


@app.cell
def _(mo, run):
    mo.plain_text(repr(run.summary["prices"]))


@app.cell
def _(mo):
    mo.md("""
    ### Optional: judge pictures live

    `judge_live.py` judges up to 3 pictures that have no review yet with Module 3's judge, and MLflow
    records every call as it happens (experiment `<run_id>-live-judge`). If every picture already has a
    review, it judges the first 3 again for the trace only and saves nothing. It makes paid calls (a
    fraction of a cent) and may add reviews to your run folder, so it is off until you turn the
    **Judge live** switch on. It needs `NEBIUS_API_KEY`, as in Module 3.
    """)


@app.cell
def _(mo):
    judge_live = mo.ui.switch(value=False, label="Judge live — paid calls")
    judge_live
    return (judge_live,)


@app.cell
def _(NB_DIR, RUN, mo, os, subprocess, sys, judge_live):
    module2_env = NB_DIR / "../../02-multi-agent-media-workflows/code/.env"
    if not judge_live.value:
        _out = "Skipped: set JUDGE_LIVE = True to judge pictures live."
    elif os.environ.get("NEBIUS_API_KEY") or module2_env.exists():
        # As a separate process: the judge runs its own event loop.
        _done = subprocess.run(
            [sys.executable, "judge_live.py", "--run", str(RUN)],
            check=True,
            cwd=NB_DIR,
            capture_output=True,
            text=True,
        )
        _out = _done.stdout + _done.stderr
    else:
        _out = "No NEBIUS_API_KEY: put it in Module 2's code/.env or your environment."
    mo.plain_text(_out)
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 3. Load the run into MLflow

    One trace per picture, one span per step. Judge verdicts become feedback on the trace, and the
    image is attached to the step that made it. One extra trace holds the fixed cost. Run the cell twice: the second time it loads nothing new.
    """)


@app.cell
def _(RUN, capture, mo, trace_run):
    _code, _log = capture(trace_run.main, ["--run", str(RUN)])
    mo.plain_text(_log.rstrip("\n"))
    return (_code,)


@app.cell
def _(mo):
    mo.md("""
    ## 4. Open one record

    The cell picks the most expensive picture (set `RECORD` to pick another). Read its steps top to
    bottom: text, image, then the judge's verdict and its reason. In the MLflow UI, open the same
    trace: the experiment named after your run → Traces (time range: All time) → this record.
    """)


@app.cell
def _(mo):
    record_field = mo.ui.text(
        value="", label="RECORD (blank: the most expensive picture)", full_width=False
    )
    record_field
    return (record_field,)


@app.cell
def _(_code, mlflow, mo, pd, record_field, run, trace_run):
    exp = mlflow.get_experiment_by_name(run.run_id)
    traces = {t.info.tags["record_id"]: t for t in trace_run.search(exp.experiment_id, run.run_id)}
    RECORD = record_field.value.strip() or max(
        (r for r in traces if r != trace_run.OVERHEAD_ID),
        key=lambda r: float(traces[r].info.tags["cost_usd"]),
    )
    trace = traces[RECORD]

    steps = sorted((s for s in trace.data.spans if s.parent_id), key=lambda s: s.start_time_ns)
    t0 = steps[0].start_time_ns
    mo.vstack(
        [
            mo.plain_text("Record: " + RECORD),
            pd.DataFrame(
                [
                    {
                        "step": s.name,
                        "starts at (s)": round((s.start_time_ns - t0) / 1e9, 3),
                        "took (s)": round((s.end_time_ns - s.start_time_ns) / 1e9, 3),
                        "cost ($)": s.attributes.get("cost_usd"),
                        "verdict": s.attributes.get("verdict"),
                        "reasons": s.attributes.get("reasons"),
                    }
                    for s in steps
                ]
            ),
        ]
    )
    return trace, traces


@app.cell
def _(mo):
    mo.md("""
    The judge's verdicts are stored as feedback, so you can filter traces by them in the UI:
    """)


@app.cell
def _(mo, trace):
    mo.plain_text(
        "\n".join(
            f"{a.name} = {a.value}  ({a.source.source_id}): {a.rationale}" for a in trace.info.assessments
        )
    )
    return ()


@app.cell
def _(mo):
    mo.md("""
    The image is attached to its step.
    """)


@app.cell
def _(io, mo, trace):
    from urllib.parse import urlsplit

    from mlflow.store.artifact.artifact_repository_registry import get_artifact_repository
    from mlflow.tracing.utils.artifact_utils import get_artifact_uri_for_trace
    from PIL import Image

    def attachment(trace, key):
        """Bytes of the last attachment called `key` in a trace."""
        span = [s for s in trace.data.spans if isinstance(s.outputs, dict) and key in s.outputs][-1]
        store = get_artifact_repository(get_artifact_uri_for_trace(trace.info))
        return store.download_trace_attachment(urlsplit(span.outputs[key]).netloc)

    # A 256 px thumbnail: marimo drops the output of a cell that embeds more than a few MB.
    _picture = Image.open(io.BytesIO(attachment(trace, "image")))
    _picture.thumbnail((256, 256))
    _buffer = io.BytesIO()
    _picture.save(_buffer, format="PNG")
    mo.image(src=_buffer.getvalue(), width=256)
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 5. Where did the time and the money go?

    Per record: time from the first step to the last, and the cost of all its steps. Then the cost per
    step type across the whole run.
    """)


@app.cell
def _(mo, pd, trace_metrics, trace_run, traces):
    records = pd.DataFrame(
        [trace_metrics.record_stats(t) for rid, t in traces.items() if rid != trace_run.OVERHEAD_ID]
    )[["record_id", "accepted", "timed", "seconds", "cost_usd"]].sort_values("cost_usd", ascending=False)
    records
    return (records,)


@app.cell
def _(mo, pd, trace_run, traces):
    by_step = pd.DataFrame(
        [
            {
                "step": s.attributes.get("name", s.name),
                "cost ($)": s.attributes.get("cost_usd", 0.0),
                "seconds": s.attributes.get("t_gen_s", 0.0),
            }
            for rid, t in traces.items()
            if rid != trace_run.OVERHEAD_ID
            for s in t.data.spans
            if s.parent_id
        ]
    )
    by_step.groupby("step").sum().sort_values("cost ($)", ascending=False).round(6)
    return ()


@app.cell
def _(mo):
    mo.md("""
    The fixed cost is not in any record: start-up, model load, waiting, and the interrupted Job's
    work are paid once per Job. This is the fixed cost from lesson 1.5, seen in a run.
    """)


@app.cell
def _(mo, trace_run, traces):
    overhead = traces[trace_run.OVERHEAD_ID]
    mo.plain_text("Fixed cost (start-up, model load, waiting): $" + overhead.info.tags["cost_usd"])
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 6. The three numbers

    `trace_metrics.py` computes them from the traces, writes
    `runs/04-evaluation-observability-production/<run_id>/trace_metrics.json`, and prints them next to the same numbers
    computed from the run's own files, as a cross-check.
    """)


@app.cell
def _(RUN, capture, mo, trace_metrics):
    _code, _log = capture(trace_metrics.main, ["--run", str(RUN)])
    mo.plain_text(_log.rstrip("\n"))
    return (_code,)


@app.cell
def _(_code, json, mo, run, runfolder):
    metrics = json.loads((runfolder.out_dir(run.run_id) / "trace_metrics.json").read_text())
    mo.plain_text(
        repr(
            {
                k: metrics[k]
                for k in [
                    "success_rate",
                    "p95_time_per_asset_s",
                    "cost_per_accepted_asset_usd",
                    "fixed_cost_share",
                    "rejected_gpu_share",
                    "most_expensive_record",
                ]
            }
        )
    )
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## 7. p95 on a small run

    p95 is the time 95 out of 100 assets beat. Only pictures with worker timings count: the interrupted
    Job stopped before writing its timings. With 20 values (the reference run), p95 falls between the two
    slowest, so one slow warm-up picture barely moves it; with the fixture's 5 it sits close to the
    slowest. Repeat this on your full run for the capstone.
    """)


@app.cell
def _(mo, records, runfolder):
    times = sorted(round(s, 3) for s in records[records["timed"]]["seconds"])
    mo.plain_text(
        f"Record times (s): {times}\n"
        f"p95: {round(runfolder.percentile(times, 95), 2)} | slowest: {times[-1]}"
    )
    return ()


@app.cell
def _(mo):
    mo.md("""
    ## Practice: trace your run

    1. Put your own Module 3 run folder in `RUN` in the first cell and run the notebook again. Copy
       its bucket files in first (see `code/README.md`).
    2. Open its slowest and its most expensive record in the MLflow UI and say why each one cost what
       it did.
    3. Keep `trace_metrics.json`: lesson 4.4 checks it against your SLO.

    To open the MLflow UI from your laptop, run `bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh ui`
    and open http://127.0.0.1:5056. For your capstone agent, `judge_live.py` shows how to trace it live.

    **Before you leave:** run `mlflow_devlab.sh status`, then `stop` if you will use your MLflow again
    soon, or `down` when you are done with the module.
    """)


if __name__ == "__main__":
    app.run()
