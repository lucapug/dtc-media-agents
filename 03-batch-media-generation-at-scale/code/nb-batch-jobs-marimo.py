import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="3.1 · Batch Jobs (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 3.1 · One child, then 25 — marimo edition

    Marimo port of `nb-batch-jobs.ipynb` (suffix `-marimo` to tell them apart). Follows the
    official notebook and [01-batch-jobs.md](../01-batch-jobs.md) section by section.

    Differences from the official `.ipynb`:

    - A `run_live` switch guards every cell that submits or waits on Jobs (they call the
      `nebius` CLI). Offline (switch OFF) the notebook is **cost-free** and safe for
      `marimo export html`; 3.1 has no bundled example, so offline cells replay your own
      last completed run (or stop with a note until you have one).
    - The bucket and run name are marimo text fields instead of `input()`; the
      `COURSE_RUN_ID` environment variable still overrides the run name.
    - Pictures and the contact sheet are shown marimo-native (`IPython.display` is not
      used).

    Run this notebook in `code/`, next to `batch_jobs.py` and `lesson_runs.py`. Needs:
    your `nebius` CLI profile, the AWS CLI with the bucket profile (Module 1), and
    `BUCKET` (or type it in the field below).

    > 💸 **Cost.** A live run submits **three paid Spot H100 Jobs**: Emma's Job first,
    > then two Jobs that can run together. Each has a one-hour timeout. Rerunning a
    > submit cell reopens its existing Job (local receipts) — that is why the paying
    > cells sit behind the `run_live` switch. Don't flip the switch while a run is in
    > progress.

    **You're done when**

    - you can find Lucas's picture, open its bucket URI, and match his Job ID to the
      shard that contains him;
    - completed plus failed equals 25 in `summary.json`;
    - `worker_overlap_s` is positive — proof the two Jobs ran together.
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
    CODE = NB_DIR if (NB_DIR / "batch_jobs.py").is_file() else NB_DIR / "code"
    sys.path.insert(0, str(CODE))
    # Optional: a .env next to the lessons (hw3 keeps one) — no-op if it doesn't exist.
    dotenv.load_dotenv(CODE / ".env", override=True)

    MODULE1 = NB_DIR.parent.parent / "01-consistent-media-generation-on-serverless-gpus"

    from batch_jobs import SpotBatch, contact_sheet, read_rows, wait_for_jobs
    from lesson_runs import live_id, previous_report, remember_run
    from spot_resume import cancel_and_wait

    return (
        CODE,
        MODULE1,
        SpotBatch,
        cancel_and_wait,
        contact_sheet,
        json,
        live_id,
        os,
        previous_report,
        read_rows,
        remember_run,
        sys,
        wait_for_jobs,
    )


@app.cell
def _(CODE):
    for _f in ("batch_jobs.py", "lesson_runs.py", "spot_resume.py"):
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
        ("NEBIUS_SUBNET_ID", "optional: only if the project has multiple subnets"),
        ("COURSE_RUN_ID", "optional: overrides the run name typed below"),
        ("HF_TOKEN", "optional: authenticated HF downloads (faster cold starts)"),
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

    The CLI checks happen inside the live cells — the setup cell verifies profile,
    project and bucket as soon as you arm `run_live`.
    """)


@app.cell
def _(mo):
    mo.md("""
    ### Run controls

    The bucket name falls back to the `BUCKET` environment variable; the run name
    falls back to `COURSE_RUN_ID`, then to the typed value. Same run name + same
    lesson = the run resumes after a kernel restart; once its summary is saved, the
    next live setup starts a new run.
    """)


@app.cell
def _(mo, os):
    bucket = mo.ui.text(
        value=os.getenv("BUCKET", ""),
        label="Course bucket (name only, no s3://)",
        placeholder="your-course-bucket",
    )
    run_name = mo.ui.text(
        value=os.getenv("COURSE_RUN_ID") or "lesson31-run1",
        label="Run name (2–37 lowercase letters, digits, hyphens)",
    )
    bucket
    run_name
    return bucket, run_name


@app.cell
def _(mo):
    mo.md("""
    ### Live switch

    ⚠️ **Live mode submits real Spot Jobs and bills real money.** Offline, every
    paying cell stops with a note and the notebook reads your last completed run.
    Before flipping it ON: `nebius` CLI profile working, AWS CLI working with the
    bucket profile. After the run: the **Clean up** cell, then
    `nebius ai job list` — nothing running.
    """)


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — submits Spot H100 Jobs (costs money, takes minutes)",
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

    Live: verifies the CLI profile, project and bucket (`SpotBatch` does it), checks
    the run name against saved summaries and prints the routing information. No Job
    is submitted here. Offline: loads your last completed run's `summary.json`.
    """)


@app.cell
def _(
    SpotBatch,
    bucket,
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
        batch = SpotBatch(_b, run_id=live_id("3.1", _rn))
        batch.check_summary("3.1")
        batch.show_account()
        folder = batch.folder
        saved_report = None
    else:
        try:
            saved = previous_report("3.1", _rn)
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
def _(mo):
    mo.md("""
    ## 1. Run Emma's Job

    Emma's row from Module 1's `kids.csv`: the same two steps from Module 1 — the
    worker reads her prepared prompt, then draws it with Sana. Each Job uses one Spot
    H100 with a one-hour limit. The submission prints the full `nebius ai job create`
    command.
    """)


@app.cell
def _(MODULE1, mo, read_rows):
    kids = read_rows(MODULE1 / "assets/kids.csv")[:25]
    emma = kids[0]
    _original = MODULE1 / "assets/example_runs/h100_k01_illustration.png"
    mo.vstack(
        [
            mo.md(f"**{emma['name']}** wants *{emma['wishlist']}* — the Module 1 original:"),
            mo.image(src=str(_original), width=240),
        ]
    )
    return emma, kids


@app.cell
def _(batch, emma, folder, json, mo, require_live, run_live):
    if run_live.value:
        require_live("Emma's Job submission — one Spot H100 Job (minutes + USD)")
        emma_job = batch.submit("emma", [emma])
    else:
        _receipt = folder / "emma-job.json"
        mo.stop(
            not _receipt.exists(),
            mo.md("⏸️ No Emma Job receipt yet. Flip `run_live` and run the setup above first."),
        )
        emma_job = json.loads(_receipt.read_text())["job_id"]
    print(emma_job)
    return (emma_job,)


@app.cell
def _(
    batch,
    emma,
    emma_job,
    folder,
    mo,
    require_live,
    run_live,
    wait_for_jobs,
):
    if run_live.value:
        require_live("Waiting for Emma's Job (billed while it runs)")
        _states = wait_for_jobs({"emma": emma_job})
        if _states["emma"] != "COMPLETED":
            raise RuntimeError(f"Check Emma's Job {emma_job} before starting the batch.")
        batch.image("emma", emma["id"]).save(folder / "emma.png")
    _png = folder / "emma.png"
    mo.stop(
        not _png.exists(),
        mo.md("⏸️ `emma.png` appears here once her Job completes and the cell above saves it."),
    )
    mo.image(src=str(_png), width=320)


@app.cell
def _(mo):
    mo.md("""
    ## 2. Split 25 children across two GPUs

    We draw Emma again as part of this new batch. Each Job gets its own CSV, output
    folder, and its own fresh VM with one GPU: the same platform, not the same GPU.
    """)


@app.cell
def _(kids):
    groups = {"kids-01-13": kids[:13], "kids-14-25": kids[13:]}
    for _label, _children in groups.items():
        print(_label, len(_children), "children", [_child["name"] for _child in _children])
    return (groups,)


@app.cell
def _(batch, groups, require_live, run_live):
    if run_live.value:
        require_live("Batch submission — two Spot H100 Jobs (minutes + USD)")
        # Submit both groups before waiting for either one.
        jobs = {_label: batch.submit(_label, _children) for _label, _children in groups.items()}
    else:
        jobs = {}
    for _label, _job_id in jobs.items():
        print(_label, _job_id)
    return (jobs,)


@app.cell
def _(jobs, require_live, run_live, saved_report, wait_for_jobs):
    if run_live.value:
        require_live("Waiting for the batch (billed while the Jobs run)")
        states = wait_for_jobs(jobs)
    else:
        states = saved_report["job_states"] if saved_report else {}
    print(states)
    return (states,)


@app.cell
def _(mo):
    mo.md("""
    ## 3. Collect results and track completed records

    A Job can stop after writing some pictures: the notebook visits the expected
    bucket key for each child and tries to open the PNG. Each row of `summary.json`
    carries the child ID, Job ID, and either the image URI or a failure reason. A
    positive `worker_overlap_s` proves the workers ran together.
    """)


@app.cell
def _(
    batch,
    contact_sheet,
    folder,
    groups,
    jobs,
    mo,
    os,
    remember_run,
    require_live,
    run_live,
    run_name,
    saved_report,
    states,
):
    if run_live.value:
        require_live("Batch results — checks every PNG and writes summary.json to the bucket")
        report, pictures = batch.results(groups, jobs, states)
        for _child_id, _picture in pictures.items():
            _picture.save(folder / f"{_child_id}.png")
        contact_sheet(report["records"], pictures).save(folder / "contact-sheet.png")
        remember_run("3.1", os.getenv("COURSE_RUN_ID") or run_name.value, folder)
    else:
        report = saved_report
        pictures = {}
    _sheet = folder / "contact-sheet.png"
    mo.stop(
        not _sheet.exists(),
        mo.md("⏸️ The contact sheet appears here after the live results cell runs."),
    )
    mo.image(src=str(_sheet), width=720)
    return (report,)


@app.cell
def _(folder, mo, report):
    print(f'{report["completed"]} completed · {report["failed"]} failed · total {len(report["records"])}')
    print("Worker overlap (seconds):", report["worker_overlap_s"])
    for _card in report["records"]:
        if _card["name"] == "Lucas":
            print(_card["job_id"], _card["image"])
            _png = folder / (_card["id"] + ".png")
            if _card["status"] == "completed" and _png.exists():
                mo.image(src=str(_png), width=320)


@app.cell
def _(mo):
    mo.md("""
    Each finished Job releases its GPU. If you stop the notebook early, cancel any
    active Job in the console — or use the **Clean up** cell below. Rerunning a submit
    cell reopens its existing Job. After a kernel restart, live setup with the same
    run name resumes the unfinished run.

    **Next:** what if one worker stops after five pictures? See `nb-spot-resume-marimo.py`.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## Clean up

    Cancels every Job of this run that hasn't ended (Emma's and the two batch Jobs).
    After a kernel restart, rerun live setup with the same run name first so this
    kernel knows the receipts again. A Job that ended stays: it doesn't bill, and its
    logs remain in the console.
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
def _(cancel_and_wait, cleanup_live, emma_job, jobs, mo):
    mo.stop(
        not cleanup_live.value,
        mo.md(
            "⏸️ Clean up: skipped. Arm it with its own switch above — it cancels every "
            "Job of this run that hasn't ended, even after a failed run."
        ),
    )
    for _label, _job_id in {"emma": emma_job, **jobs}.items():
        print(_label, _job_id, cancel_and_wait(_job_id, _label))


if __name__ == "__main__":
    app.run()
