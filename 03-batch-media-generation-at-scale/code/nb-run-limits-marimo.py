import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="3.4 · Run Limits (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 3.4 · One Spot Job with limits — marimo edition

    Marimo port of `nb-run-limits.ipynb` (suffix `-marimo` to tell them apart). Follows
    the official notebook and [04-run-limits.md](../04-run-limits.md) section by section.

    Differences from the official `.ipynb`:

    - A `run_live` switch guards the supervised-run cell (it submits **one paid Spot
      H100 Job** and reviews pictures with the judge while the worker waits). Offline
      (switch OFF) the notebook is **cost-free** and safe for `marimo export html` — it
      opens on the free bundled example (`run_name` = `course-example`), or replays your
      own last completed run.
    - The three limits, the rates, the bucket and run name are marimo fields instead of
      constants/`input()`; `COURSE_RUN_ID` still overrides the run name.
    - Input validation, the stop-reason table and the summary counts are unchanged —
      they run offline too.

    Run this notebook in `code/`, next to `run_limits.py` and `limited_worker.py`.
    Needs: your `nebius` CLI profile, the AWS CLI with the bucket profile, and
    `NEBIUS_API_KEY` for the judge (Module 2's `code/.env`, or the environment).

    > 💸 **Cost.** A live run submits **one paid Spot H100 Job** (the recorded one ran
    > 6 min 53 s for an estimated **0.0984 USD** of GPU time plus judge tokens). The
    > deadline, the budget check and the acceptance floor are enforced by the notebook
    > while it supervises the Job — **keep this notebook connected** until the run
    > ends; the worker enforces the deadline locally too, and the native one-hour Job
    > timeout is only the fallback.

    **You're done when**

    - you can explain why a Job marked `COMPLETED` left 20 orders untouched;
    - you can reconcile the saved pictures, verdicts and spend from `summary.json`
      (`generated` / `reviewed` / `unstarted`, then the acceptance rate);
    - you can name the `stop_reason` and the limits that produced it.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## 0. Setup
    """)


@app.cell
def _():
    import json
    import os
    import sys
    from pathlib import Path

    import dotenv

    NB_DIR = Path(__file__).parent
    CODE = NB_DIR if (NB_DIR / "run_limits.py").is_file() else NB_DIR / "code"
    sys.path.insert(0, str(CODE))
    # Optional: a .env next to the lessons — no-op if it doesn't exist.
    dotenv.load_dotenv(CODE / ".env", override=True)

    MODULE1 = NB_DIR.parent.parent / "01-consistent-media-generation-on-serverless-gpus"

    from batch_costs import check_judge_account
    from batch_jobs import SpotBatch, read_rows
    from lesson_runs import live_id, previous_report, remember_run
    from module2 import LLMPrice
    from run_limits import run_with_limits, validate_order
    from spot_resume import cancel_and_wait

    return (
        CODE,
        LLMPrice,
        MODULE1,
        SpotBatch,
        cancel_and_wait,
        check_judge_account,
        json,
        live_id,
        os,
        previous_report,
        read_rows,
        remember_run,
        run_with_limits,
        sys,
        validate_order,
    )


@app.cell
def _(CODE):
    for _f in (
        "batch_costs.py",
        "batch_jobs.py",
        "lesson_runs.py",
        "limited_worker.py",
        "limits_models.py",
        "module2.py",
        "run_limits.py",
        "spot_resume.py",
    ):
        assert (CODE / _f).is_file(), f"{_f} not found next to this notebook (the guide's Setup)"


@app.cell
def _(mo, sys):
    # Environment guard: the notebook must run on the course venv. A different
    # interpreter carries a different nebius SDK copy whose hardcoded certificate
    # paths may differ (2026-12-04 incident: "System certificate bundle not found"
    # reappearing after a notebook reload on the wrong interpreter).
    import nebius.base.tls_certificates as _tls

    try:
        _tls.get_system_certificates()
        _env_ok, _env_msg = True, sys.executable
    except RuntimeError as e:
        _env_ok, _env_msg = False, f"{e} — interpreter: {sys.executable}"
    mo.stop(
        not _env_ok,
        mo.md(
            f"""⛔ Nebius SDK certificates not resolvable: {_env_msg}.

            Select the course interpreter (`.venv/bin/python` of this repo — in the
            picker it shows under the project-name label) and reload the notebook."""
        ),
    )
    sys.executable


@app.cell
def _(mo, os):
    checks = [
        ("BUCKET", "Object Storage for Jobs (name only, no s3://) — or type it below"),
        ("NEBIUS_API_KEY", "the judge: Token Factory key (Module 2 code/.env or environment)"),
        ("NEBIUS_SUBNET_ID", "optional: only if the project has multiple subnets"),
        ("COURSE_RUN_ID", "optional: overrides the run name typed below"),
    ]
    rows = "\n".join(
        f"| `{name}` | {what} | {'set' if os.getenv(name) else 'MISSING'} |"
        for name, what in checks
    )
    mo.md(f"""
    ## Pre-flight

    | Variable | What it is | Status |
    |---|---|---|
    {rows}

    The live setup cell verifies the judge model is available on the account before
    the Job is submitted. The bundled example runs without credentials.
    """)


@app.cell
def _(mo):
    mo.md("""
    ### Prices and assumptions

    A live run uses the rates below; the saved summary keeps the prices used on that
    run. The budget is an application spending limit: the notebook estimates GPU cost
    for the full time allowance plus a review allowance for every order **before**
    submitting, then re-checks elapsed GPU time and judge spend at each checkpoint.
    """)


@app.cell
def _(mo, os):
    budget_usd = mo.ui.number(
        value=0.25, start=0.01, step=0.01, label="Budget (USD, GPU + judge estimates)",
    )
    timeout_minutes = mo.ui.number(
        value=10, start=1, stop=55, step=1,
        label="Deadline (minutes — starts before the GPU is provisioned)",
    )
    min_acceptance = mo.ui.number(
        value=0.70, start=0.0, stop=1.0, step=0.05,
        label="Acceptance floor (cumulative PASS rate per checkpoint)",
    )
    spot_rate = mo.ui.number(
        value=0.85, start=0.01, step=0.01, label="Spot rate (USD per H100-hour)",
    )
    judge_input_per_m = mo.ui.number(
        value=0.10, start=0.0, step=0.01, label="Judge input (USD per million tokens)",
    )
    judge_output_per_m = mo.ui.number(
        value=0.30, start=0.0, step=0.01, label="Judge output (USD per million tokens)",
    )
    bucket = mo.ui.text(
        value=os.getenv("BUCKET", ""),
        label="Course bucket (live only)",
        placeholder="your-course-bucket",
    )
    run_name = mo.ui.text(
        value=os.getenv("COURSE_RUN_ID") or "course-example",
        label="Run name (choose your own for a live run)",
    )
    budget_usd
    timeout_minutes
    min_acceptance
    spot_rate
    judge_input_per_m
    judge_output_per_m
    bucket
    run_name
    return (
        bucket,
        budget_usd,
        judge_input_per_m,
        judge_output_per_m,
        min_acceptance,
        run_name,
        spot_rate,
        timeout_minutes,
    )


@app.cell
def _(LLMPrice, judge_input_per_m, judge_output_per_m):
    judge_price = LLMPrice(
        input_per_m=float(judge_input_per_m.value), output_per_m=float(judge_output_per_m.value)
    )
    return (judge_price,)


@app.cell
def _(mo):
    mo.md("""
    ### Live switch

    ⚠️ **Live mode starts one real Spot Job and bills real money.** The notebook
    supervises it: it reviews each group of five saved pictures and tells the warm
    worker whether to continue. **Keep the notebook connected** while it supervises;
    the worker also enforces the deadline locally (SIGALRM), and the native one-hour
    Job timeout is the fallback if the notebook disconnects during provisioning.
    After the run: the **Clean up** cell, then `nebius ai job list` — nothing running.
    """)


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — one supervised Spot H100 Job + judge (about 0.10 USD, ~7 min)",
    )
    run_live
    return (run_live,)


@app.cell
def _(mo, run_live):
    def require_live(what: str):
        mo.stop(
            not run_live.value,
            mo.md(
                f"⏸️ {what}: skipped. Flip the switch above to run live — and run the "
                "**Clean up** cell afterwards, whatever happens."
            ),
        )

    return (require_live,)


@app.cell
def _(mo):
    mo.md("""
    ### Setup — connect to the account, or replay

    Live: verifies account, bucket and judge access; no Job is submitted here. Offline:
    `course-example` reads the bundled recording; any other name replays your own last
    completed run.
    """)


@app.cell
async def _(
    SpotBatch,
    bucket,
    check_judge_account,
    json,
    live_id,
    mo,
    os,
    previous_report,
    run_live,
    run_name,
):
    _rn = os.getenv("COURSE_RUN_ID") or run_name.value
    if run_live.value:
        _b = bucket.value.strip()
        mo.stop(
            not _b,
            mo.md("⚠️ Set the bucket name above (or export `BUCKET` before starting marimo)."),
        )
        mo.stop(
            _rn == "course-example",
            mo.md("⚠️ `course-example` is the bundled replay — choose your own run name for a live run."),
        )
        batch = SpotBatch(_b, run_id=live_id("3.4", _rn))
        batch.check_summary("3.4")
        batch.show_account()
        await check_judge_account()
        folder = batch.folder
        saved_report = None
    else:
        try:
            saved = previous_report("3.4", _rn)
        except FileNotFoundError as _err:
            mo.stop(
                True,
                mo.md(
                    f"⏸️ No completed run to replay for `{_rn}`: {_err} Flip `run_live` "
                    "above to start one."
                ),
            )
        folder = saved.parent
        saved_report = json.loads(saved.read_text())
        batch = None
    return batch, folder, saved_report


@app.cell
def _(MODULE1, mo, read_rows):
    orders = read_rows(MODULE1 / "assets/kids.csv")[:25]
    _first = ", ".join(o["name"] for o in orders[:5])
    mo.md(f"""
    ## 1. Set the orders

    All {len(orders)} orders go to one worker, just like the winning setup in 3.3. It
    loads the drawing model once, draws five, then waits for the lesson 2.4 judge to
    check each order's must-show and must-not-show items before starting picture six.
    First five: {_first}.
    """)
    return (orders,)


@app.cell
def _(mo):
    mo.md("""
    ## 2. Test one failed record

    Blank the wishlist on a copy of Sofia's order: the live cell uses the same
    validation for every order before submission, so this demonstration adds no
    generation failure to the report. Her real row still has the paint set.
    """)


@app.cell
def _(orders, validate_order):
    try:
        validate_order({**orders[3], "wishlist": ""})
    except ValueError as error:
        print("Validation failed:", error)
    else:
        raise AssertionError("An empty wishlist passed validation")
    print("Sofia's real order:", orders[3]["wishlist"])


@app.cell
def _(mo):
    mo.md("""
    ## 3. Start the Job and watch the checkpoints

    The worker saves each picture in Object Storage; after five it writes
    `orders/ready-5` and waits (Sana stays loaded) while the notebook reviews the
    actual PNGs, checks budget and time, and writes `orders/decision-5`. Any stop
    decision tells the worker to exit — that is why Nebius can report `COMPLETED`
    while 20 orders were never started. The number in each marker is the cumulative
    count, so a worker waiting for picture ten cannot consume the earlier decision.
    """)


@app.cell
async def _(
    batch,
    budget_usd,
    folder,
    judge_price,
    min_acceptance,
    orders,
    os,
    remember_run,
    require_live,
    run_live,
    run_name,
    run_with_limits,
    saved_report,
    spot_rate,
    timeout_minutes,
):
    if run_live.value:
        require_live("The supervised run — one Spot H100 Job + judge (about 0.10 USD, ~7 min)")
        report = await run_with_limits(
            batch,
            orders,
            budget_usd=float(budget_usd.value),
            timeout_minutes=float(timeout_minutes.value),
            min_acceptance=float(min_acceptance.value),
            spot_rate=float(spot_rate.value),
            price=judge_price,
        )
        remember_run("3.4", os.getenv("COURSE_RUN_ID") or run_name.value, folder)
    else:
        report = saved_report
    print("Job:", report["job_id"], "·", report["job_state"])
    for _picture in report["reviews"]:
        print(_picture["name"], _picture["verdict"])
    print("Stop reason:", report["stop_reason"])
    return (report,)


@app.cell
def _(mo):
    mo.md("""
    ## 4. Read the run summary

    Check how many PNGs reached the bucket and which orders never started. Compare
    `generated`, `reviewed` and `unstarted` before interpreting the acceptance rate:
    an unstarted order has neither a draft nor a verdict, and `awaiting_review` marks
    drafts that were never judged (a stop between `ready` and `decision`).
    """)


@app.cell
def _(batch, bucket, report, run_live):
    print(
        f"{report['queued']} queued · {report['generated']} generated · "
        f"{report['generation_failures']} generation failures · {report['unstarted']} unstarted"
    )
    print(f"{report['accepted']} accepted · {report['not_accepted']} not accepted")
    if report["acceptance_rate"] is not None:
        print(
            f"Acceptance: {report['acceptance_rate']:.0%} "
            f"(floor {report['limits']['min_acceptance']:.0%})"
        )
    print(f"Job time: {report['elapsed_seconds'] / 60:.2f} minutes")
    print(
        f"Estimated cost: {report['estimated_gpu_usd']:.4f} USD GPU + "
        f"{report['estimated_judge_usd']:.4f} USD judge = {report['estimated_cost_usd']:.4f} USD"
    )
    print("First unstarted order:", next(iter(report["unstarted_ids"]), "none"))
    if run_live.value:
        print(f"s3://{bucket.value.strip()}/{batch.prefix}/summary.json")


@app.cell
def _(mo):
    mo.md("""
    ### Stop reasons

    | `stop_reason` | What happened |
    |---|---|
    | `queue_completed` | The final group was reviewed and all limits allowed it to finish. |
    | `acceptance_rate_below_minimum` | Cumulative PASS fraction fell below the floor. |
    | `budget_limit` | Too little room for the pending reviews, or the budget was reached after review. A refusal before submission raises an error without creating a Job. |
    | `job_timeout` | The shared deadline expired during startup, drawing or review. |
    | `controller_error` | The notebook hit an unexpected error while supervising: inspect the traceback and the Job's terminal state. |
    | lowercase platform state (`failed`, `cancelled`) | The Job reached a terminal state before a checkpoint stop reason was recorded: inspect its logs. |

    The published example replays verdicts saved with an earlier version of the
    checklist: 3 of 5 passed (60%, below the 70% floor) and 20 orders were never
    drawn. Practice: set the floor to 0.50 and evaluate `3 / 5` — would this
    checkpoint stop on quality? A live rerun with the lower floor shows
    `decision-5 = continue` and then `ready-10` under the same Job ID.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## Clean up

    Cancels this run's Job if it hasn't ended (the supervisor normally already
    stopped or cancelled it). After a kernel restart, rerun live setup with the same
    run name first so this kernel knows the receipt again.
    """)


@app.cell
def _(mo):
    cleanup_live = mo.ui.switch(
        value=False,
        label="Arm Clean up — calls the nebius CLI only (no Jobs started; usable anytime)",
    )
    cleanup_live
    return (cleanup_live,)


@app.cell
def _(cancel_and_wait, cleanup_live, folder, json, mo):
    mo.stop(
        not cleanup_live.value,
        mo.md(
            "⏸️ Clean up: skipped. Arm it with its own switch above — it cancels this "
            "run's Job if it hasn't ended, even after a failed run."
        ),
    )
    _receipt = folder / "orders-job.json"
    mo.stop(
        not _receipt.exists(),
        mo.md("No Job receipt yet — run the live cells first (the receipt is written at submission)."),
    )
    _data = json.loads(_receipt.read_text())
    if "job_id" in _data:
        print("orders", cancel_and_wait(_data["job_id"], "orders"))


if __name__ == "__main__":
    app.run()
