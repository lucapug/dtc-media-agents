import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="3.3 · Batch Costs (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 3.3 · How many GPUs would you book? — marimo edition

    Marimo port of `nb-batch-costs.ipynb` (suffix `-marimo` to tell them apart). Follows
    the official notebook and [03-optimizing-cost.md](../03-optimizing-cost.md) section
    by section.

    Differences from the official `.ipynb`:

    - A `run_live` switch guards the comparison cell (it submits **31 Spot Jobs** and
      calls the judge). Offline (switch OFF) the notebook is **cost-free** and safe for
      `marimo export html` — it opens on the free bundled example (`run_name` =
      `course-example`), or replays your own last completed run.
    - The deadline, the three rates and `parallel` are marimo fields instead of
      constants; `COURSE_RUN_ID` still overrides the run name.
    - The examples gallery is marimo-native (`costs.show_examples` is matplotlib and
      `IPython.display`-based); the two report tables are rendered through `mo.md`.

    Run this notebook in `code/`, next to `batch_costs.py` and `batch_jobs.py`. Needs:
    your `nebius` CLI profile, the AWS CLI with the bucket profile, and `NEBIUS_API_KEY`
    for the judge (in Module 2's `code/.env`, or the environment).

    > 💸 **Cost.** A live comparison submits **31 paid Spot H100 Jobs**, allows at most
    > one recovery Job, and reviews up to 75 pictures: the recording cost **about 3.03
    > USD** over roughly 59 minutes. It used five GPUs at once; a fresh account's quota
    > is two preemptible VMs per region — **check your quota and set `parallel` below
    > before submitting**. Changing concurrency changes the deadline result. The judge
    > needs a valid Token Factory key before any Job is submitted.

    **You're done when**

    - you can say which setups delivered all 25 drafts by the deadline;
    - among those, you can defend the cheapest one with a time, a PASS count and a
      cost per accepted picture;
    - you can explain where the time went (startup + model load vs drawing).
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
    CODE = NB_DIR if (NB_DIR / "batch_costs.py").is_file() else NB_DIR / "code"
    sys.path.insert(0, str(CODE))
    # Optional: a .env next to the lessons — no-op if it doesn't exist.
    dotenv.load_dotenv(CODE / ".env", override=True)

    MODULE1 = NB_DIR.parent.parent / "01-consistent-media-generation-on-serverless-gpus"

    import batch_costs as costs
    from batch_jobs import SpotBatch, read_rows
    from lesson_runs import live_id, previous_report, remember_run
    from module2 import LLMPrice
    from spot_resume import cancel_and_wait

    return (
        CODE,
        LLMPrice,
        MODULE1,
        SpotBatch,
        cancel_and_wait,
        costs,
        json,
        live_id,
        os,
        previous_report,
        read_rows,
        remember_run,
        sys,
    )


@app.cell
def _(CODE):
    for _f in (
        "batch_costs.py",
        "batch_jobs.py",
        "lesson_runs.py",
        "module2.py",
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
    any Job is submitted. The bundled example runs without credentials.
    """)


@app.cell
def _(mo):
    mo.md("""
    ### Prices and assumptions

    Use your current Spot and judge prices for a live comparison; the saved run keeps
    its original quotes. The Spot quote differs from 3.2 because runs are priced at
    different times.
    """)


@app.cell
def _(mo, os):
    deadline_minutes = mo.ui.number(
        value=10, start=1, stop=60, step=1, label="Draft deadline (minutes)",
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
    parallel = mo.ui.number(
        value=5, start=1, stop=8, step=1,
        label="Concurrent Jobs (recording used 5 — keep it for a comparable deadline)",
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
    deadline_minutes
    spot_rate
    judge_input_per_m
    judge_output_per_m
    parallel
    bucket
    run_name
    return (
        bucket,
        deadline_minutes,
        judge_input_per_m,
        judge_output_per_m,
        parallel,
        run_name,
        spot_rate,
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

    ⚠️ **Live mode submits 31 real Spot Jobs plus the judge and bills real money.**
    Offline, the comparison cell stops with a note and the notebook reads the bundled
    example or your own last completed run. Before flipping it ON: `nebius` CLI
    profile working, AWS CLI working with the bucket profile, judge key available,
    quota for `parallel` preemptible VMs. After the run: the **Clean up** cell, then
    `nebius ai job list` — nothing running.
    """)


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — 31 Spot Jobs + judge reviews (about 3 USD, takes ~1 hour)",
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

    Live: verifies account, bucket and judge access; no Job is submitted here. The
    comparison allows one recovery Job (only in the one-child setup) and reviews up to
    75 pictures. Offline: `course-example` reads the bundled recording; any other name
    replays your own last completed run.
    """)


@app.cell
async def _(
    SpotBatch,
    bucket,
    costs,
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
        batch = SpotBatch(_b, run_id=live_id("3.3", _rn))
        batch.check_summary("3.3")
        batch.show_account()
        await costs.check_judge_account()
        folder = batch.folder
        saved_report = None
    else:
        try:
            saved = previous_report("3.3", _rn)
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
    kids = read_rows(MODULE1 / "assets/kids.csv")[:25]
    _lines = "\n".join(f"- **{_kid['name']}** ordered {_kid['wishlist']}" for _kid in (kids[0], kids[3]))
    mo.md(f"""
    {len(kids)} orders are waiting. At the deadline below, the review team needs a
    draft for every order.

    {_lines}
    """)
    return (kids,)


@app.cell
def _(mo):
    mo.md("""
    ## Give each worker a list

    Each Job starts one GPU and loads the Module 1 drawing model. It draws a separate
    picture for each child on its list, in order. With five GPUs available: which
    plan would you try first?
    """)


@app.cell
def _(costs, kids):
    groups = {
        "one": costs.split_kids(kids, 1),
        "five": costs.split_kids(kids, 5),
        "all": [kids],
    }
    print("Jobs   Orders per Job")
    for _jobs in groups.values():
        print(f"{len(_jobs):4}   {len(_jobs[0]):2}")
    return (groups,)


@app.cell
def _(mo):
    mo.md("""
    ## Who made the handoff?

    The clock starts when the first Job is submitted and stops when the last Job
    finishes, including recovery. Image review happens separately. In the one-child
    setup five Jobs start together and the controller waits for each wave; every one
    of the 25 Jobs pays its own startup and load.
    """)


@app.cell
async def _(
    batch,
    costs,
    deadline_minutes,
    folder,
    groups,
    judge_price,
    mo,
    os,
    parallel,
    remember_run,
    require_live,
    run_live,
    run_name,
    saved_report,
    spot_rate,
):
    if run_live.value:
        require_live("The comparison — 31 Spot Jobs + judge reviews (about 3 USD, ~1 hour)")
        report = await costs.record_comparison(
            batch,
            groups,
            spot_rate=float(spot_rate.value),
            price=judge_price,
            parallel=int(parallel.value),
        )
        remember_run("3.3", os.getenv("COURSE_RUN_ID") or run_name.value, folder)
    else:
        report = saved_report
    mo.md(costs.deadline_table(report, float(deadline_minutes.value)).data)
    return (report,)


@app.cell
def _(mo):
    mo.md("""
    ## Would you send these two pictures?

    Decide which order you would approve, then read the judge's verdicts below. A
    live run uses lesson 2.4's must-show and must-not-show checklist for each order.
    """)


@app.cell
def _(CODE, batch, folder, kids, mo, run_live):
    _items = []
    for _kid in (kids[0], kids[3]):
        if run_live.value:
            _local = folder / f"{_kid['id']}-example.png"
            if not _local.exists():
                batch.image("five-01", _kid["id"]).save(_local)
            _src = str(_local)
        else:
            _src = str(CODE.parent / "assets" / "batch-costs" / f"{_kid['id']}.jpg")
        _items.append(
            mo.vstack(
                [mo.image(src=_src, width=240), mo.plain_text(f"{_kid['name']} wants {_kid['wishlist']}")],
            )
        )
    mo.hstack(_items, wrap=True)


@app.cell
def _(mo, report):
    _lines = []
    for _review in report["runs"]["five"][0]["pictures"]:
        if _review["id"] in {"k01", "k04"}:
            _lines.append(f"**{_review['name']} · {_review['verdict']}**")
            if "criteria" in _review:  # The bundled recording saved one note per criterion.
                for _criterion in _review["criteria"]:
                    if _criterion["id"] == "must_show":
                        _lines.append(f"- {_criterion['note']}")
            else:
                for _problem in _review.get("reasons") or []:
                    _lines.append(f"- {_problem}")
                if _review.get("fix"):
                    _lines.append(f"- Suggested fix: {_review['fix']}")
    mo.md("\n".join(_lines) or "(no verdicts)")


@app.cell
def _(mo):
    mo.md("""
    ## What did a keeper cost?

    Add up GPU time and review fees across the whole run — including rejected
    pictures and Spot recovery — then divide by the number of pictures that earned a
    PASS. Compare only the options that made the deadline and delivered the same
    quality.
    """)


@app.cell
def _(costs, mo, report):
    mo.md(costs.comparison_table(report).data)


@app.cell
def _(mo):
    mo.md("""
    In the published example, all 25 drafts made the handoff with one Job: startup and
    loading took 6.6 minutes, drawing about 25 seconds, and 12 pictures passed. The
    bundled replay was judged with Gemma 3 27B and an earlier version of the checklist,
    so a fresh run can give different verdicts. Estimates exclude disks, storage and
    discounts.

    Try a six-minute deadline and rerun just the deadline table: which setup still
    makes the handoff? Before renting more GPUs, look at where the 25-child Job's time
    actually went.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## Clean up

    Cancels this run's Jobs that haven't ended (from the local receipts: the 25
    one-child Jobs, the five five-child Jobs, the all-child Job and any recovery).
    After a kernel restart, rerun live setup with the same run name first so this
    kernel knows the receipts again. A Job that ended stays: it doesn't bill.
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
def _(batch, cancel_and_wait, cleanup_live, json, mo):
    mo.stop(
        not cleanup_live.value,
        mo.md(
            "⏸️ Clean up: skipped. Arm it with its own switch above — it cancels every "
            "Job of this run that hasn't ended, even after a failed run."
        ),
    )
    mo.stop(
        batch is None,
        mo.md("No live setup in this kernel yet — rerun live setup first so the receipts exist."),
    )
    for _receipt in sorted(batch.folder.glob("*-job.json")):
        _data = json.loads(_receipt.read_text())
        if "job_id" in _data:
            print(_receipt.stem, cancel_and_wait(_data["job_id"], _receipt.stem))


if __name__ == "__main__":
    app.run()
