import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium", app_title="3.2 · Spot Resume (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 3.2 · Stop after five pictures — marimo edition

    Marimo port of `nb-spot-resume.ipynb` (suffix `-marimo` to tell them apart). Follows
    the official notebook and [02-spot-and-interruption.md](../02-spot-and-interruption.md)
    section by section.

    Differences from the official `.ipynb`:

    - A `run_live` switch guards every cell that submits, waits on or cancels Jobs
      (they call the `nebius` CLI and touch the bucket). Offline (switch OFF) the
      notebook is **cost-free** and safe for `marimo export html`; 3.2 has no bundled
      example, so offline cells replay your own last completed run (or stop with a note
      until you have one).
    - The bucket, run name, pause point and both hourly rates are marimo fields
      instead of `input()`/constants; `COURSE_RUN_ID` still overrides the run name.
    - Pictures are shown marimo-native (`IPython.display` is not used).

    Run this notebook in `code/`, next to `batch_jobs.py`, `spot_resume.py` and
    `pause_worker.py`. Needs: your `nebius` CLI profile, the AWS CLI with the bucket
    profile, and the same bucket you used in 3.1.

    > 💸 **Cost.** A live run submits **two paid Spot H100 Jobs in sequence**. The
    > demo worker keeps the GPU **while it pauses** — run the cancel cell promptly.
    > Each Job has a one-hour timeout; rerunning a submit cell reopens its Job via
    > local receipts. Don't flip the switch while a run is in progress.

    **You're done when**

    - you can account for all 25 pictures (5 original + 20 resumed);
    - the four assertions pass: the resume Job drew exactly its assigned orders and no
      original fingerprint changed (`regenerated_count` stays 0 — by construction);
    - you can read the GPU savings for the two attempts from `summary.json`.
    """)
    return


@app.cell
def _(mo):
    mo.md("""
    ## 0. Setup
    """)
    return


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

    from batch_jobs import SpotBatch, read_rows, wait_for_jobs
    from lesson_runs import live_id, previous_report, remember_run
    from spot_resume import (
        cancel_and_wait,
        drawn_order_ids,
        fingerprints,
        first_snapshot,
        save_summary,
        submit_pausing_worker,
        wait_for_pictures,
    )

    return (
        CODE,
        MODULE1,
        SpotBatch,
        cancel_and_wait,
        drawn_order_ids,
        fingerprints,
        first_snapshot,
        json,
        live_id,
        os,
        previous_report,
        read_rows,
        remember_run,
        save_summary,
        submit_pausing_worker,
        sys,
        wait_for_jobs,
        wait_for_pictures,
    )


@app.cell
def _(CODE):
    for _f in ("batch_jobs.py", "lesson_runs.py", "spot_resume.py", "pause_worker.py"):
        assert (CODE / _f).is_file(), f"{_f} not found next to this notebook (the guide's Setup)"
    return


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
    return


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
    return


@app.cell
def _(mo):
    mo.md("""
    ### Run controls and prices

    The two rates are the H100 quotes this notebook prices the savings with: spot vs
    on-demand, USD per GPU-hour — **set them to today's price before a live run**
    (https://docs.nebius.com/signup-billing/spot-prices ·
    https://docs.nebius.com/compute/resources/pricing). The saved summary keeps the
    rates used on the run.
    """)
    return


@app.cell
def _(mo, os):
    bucket = mo.ui.text(
        value=os.getenv("BUCKET", ""),
        label="Course bucket (name only, no s3://)",
        placeholder="your-course-bucket",
    )
    run_name = mo.ui.text(
        value=os.getenv("COURSE_RUN_ID") or "lesson32-run1",
        label="Run name (keep it through cancellation and recovery)",
    )
    pause_after = mo.ui.number(
        value=5, start=1, stop=24, step=1, label="Pause after this many saved pictures",
    )
    spot_rate = mo.ui.number(
        value=2.28, start=0.01, step=0.01, label="Spot rate (USD per H100-hour)",
    )
    regular_rate = mo.ui.number(
        value=4.50, start=0.01, step=0.01, label="On-demand rate (USD per H100-hour)",
    )
    bucket
    run_name
    pause_after
    spot_rate
    regular_rate
    return bucket, pause_after, regular_rate, run_name, spot_rate


@app.cell
def _(mo):
    mo.md("""
    ### Live switch

    ⚠️ **Live mode submits real Spot Jobs and bills real money** — and the demo
    worker **keeps the GPU while it pauses**, so run the cancel cell promptly after
    the fifth picture. Offline, every paying cell stops with a note. After the run:
    the **Clean up** cell, then `nebius ai job list` — nothing running.
    """)
    return


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — submits and cancels Spot H100 Jobs (costs money, takes minutes)",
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

    Keep the same run name, project and bucket through cancellation and recovery.
    After a kernel restart, rerun live setup on this computer to resume the
    unfinished run.
    """)
    return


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
        batch = SpotBatch(_b, run_id=live_id("3.2", _rn))
        batch.check_summary("3.2")
        batch.show_account()
        folder = batch.folder
        saved_report = None
    else:
        try:
            saved = previous_report("3.2", _rn)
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
def _(MODULE1, read_rows):
    kids = read_rows(MODULE1 / "assets/kids.csv")[:25]
    return (kids,)


@app.cell
def _(mo):
    mo.md("""
    ## 1. Give the worker all 25 names

    The demo worker (`pause_worker.py`, Module 1 drawing code) saves each PNG to the
    bucket and pauses after the fifth so you can inspect the checkpoint. The GPU stays
    allocated until you cancel the Job — a real Spot interruption can happen between
    any two pictures.
    """)
    return


@app.cell
def _(
    batch,
    kids,
    pause_after,
    require_live,
    run_live,
    saved_report,
    submit_pausing_worker,
):
    if run_live.value:
        require_live("Pausing worker — one Spot H100 Job (minutes + USD)")
        first_job = submit_pausing_worker(batch, "first", kids, pause_after=int(pause_after.value))
    else:
        first_job = saved_report["jobs"]["first"]
    print(first_job)
    return (first_job,)


@app.cell
def _(
    batch,
    first_job,
    folder,
    kids,
    mo,
    pause_after,
    require_live,
    run_live,
    wait_for_pictures,
):
    if run_live.value:
        require_live("Waiting for the checkpoint (the worker stays on the GPU while paused)")
        wait_for_pictures(batch, first_job, "first", int(pause_after.value))
        batch.image("first", kids[0]["id"]).save(folder / "emma.png")
    _png = folder / "emma.png"
    mo.stop(
        not _png.exists(),
        mo.md("⏸️ `emma.png` appears here once the first five pictures are in the bucket."),
    )
    mo.image(src=str(_png), width=240)
    return


@app.cell
def _(mo):
    mo.md("""
    ## 2. Cancel the Job

    Run this while the worker is paused. The saved PNG is the checkpoint: the notebook
    opens each saved file, checks that it is complete, and records its SHA-256
    fingerprint and storage timestamp in `before-resume.json` (in the bucket and
    locally). Emma's picture is already durable even though her Job stopped. An
    incomplete upload stays eligible for recovery.
    """)
    return


@app.cell
def _(
    batch,
    cancel_and_wait,
    first_job,
    first_snapshot,
    folder,
    json,
    mo,
    require_live,
    run_live,
):
    if run_live.value:
        require_live("Cancel + snapshot — expects the worker paused after its checkpoint")
        cancel_and_wait(first_job, "first")
        before = first_snapshot(batch)
    else:
        _snapshot = folder / "before-resume.json"
        mo.stop(
            not _snapshot.exists(),
            mo.md("⏸️ `before-resume.json` appears here after a live run reaches this point."),
        )
        before = json.loads(_snapshot.read_text())
    return (before,)


@app.cell
def _(before, kids, mo):
    _saved = [kid["name"] for kid in kids if kid["id"] in before]
    mo.md(f"Saved before resume: **{', '.join(_saved)}** ({len(before)} pictures)")
    return


@app.cell
def _(mo):
    mo.md("""
    ## 3. Resume with the missing names

    The second Job receives only these rows and writes to `resume/`, so we can tell
    which worker drew each picture.
    """)
    return


@app.cell
def _(before, kids):
    remaining = [kid for kid in kids if kid["id"] not in before]
    print(f"{len(before)} saved, {len(remaining)} left")
    print([kid["name"] for kid in remaining])
    return (remaining,)


@app.cell
def _(
    batch,
    mo,
    remaining,
    require_live,
    run_live,
    saved_report,
    wait_for_jobs,
):
    if run_live.value:
        require_live("Resume Job — one Spot H100 Job (minutes + USD)")
        if not 0 < len(remaining) < 25:
            mo.stop(True, mo.md("This demonstration needs a partly finished batch."))
        resume_job = batch.submit("resume", remaining)
        state = wait_for_jobs({"resume": resume_job})["resume"]
        if state != "COMPLETED":
            raise RuntimeError(f"Check the resume Job {resume_job} before continuing.")
    else:
        resume_job = saved_report["jobs"]["resume"]
        state = saved_report["job_states"]["resume"]
    print(resume_job, state)
    return (resume_job,)


@app.cell
def _(mo):
    mo.md("""
    ## 4. Did we redraw anyone?

    Read the child IDs the second worker **actually drew** from its timing file
    (`metrics_batch.json`), compare them with the pictures saved before cancellation,
    then recheck that every original file still has the same fingerprint and
    timestamp. The "0 regenerated" check passes *by construction* — the controller
    removed the completed children and the second worker uses a separate folder;
    these assertions verify that the worker followed that plan.
    """)
    return


@app.cell
def _(
    batch,
    before,
    drawn_order_ids,
    fingerprints,
    folder,
    json,
    mo,
    remaining,
    require_live,
    run_live,
    saved_report,
):
    if run_live.value:
        require_live("Verification — reads the bucket (no new Jobs)")
        drawn = drawn_order_ids(batch, "resume")
        originals = fingerprints(batch, "first")
        resumed = fingerprints(batch, "resume")
        (folder / "after-resume.json").write_text(
            json.dumps({"first": originals, "resume": resumed})
        )
    else:
        drawn = set(saved_report["drawn_on_resume"])
        _after = folder / "after-resume.json"
        mo.stop(
            not _after.exists(),
            mo.md("⏸️ `after-resume.json` appears here after a live run reaches this point."),
        )
        _after_data = json.loads(_after.read_text())
        originals, resumed = _after_data["first"], _after_data["resume"]

    redrawn = sorted(drawn.intersection(before))
    expected = {kid["id"] for kid in remaining}

    assert drawn == expected, "The resume Job drew a different set of orders than assigned."
    assert expected == set(resumed), "The saved resume pictures differ from the assigned orders."
    assert originals == before, "The original pictures changed after the resume Job."
    assert not redrawn, f"The resume Job redrew completed orders: {redrawn}"

    print("Emma before:", before["k01"]["sha256"][:16])
    print("Emma after: ", originals["k01"]["sha256"][:16])
    print(f"{len(before)} originals unchanged + {len(drawn)} new = 25 pictures")
    print("Previously finished pictures drawn again:", len(redrawn))
    return (drawn,)


@app.cell
def _(mo):
    mo.md("""
    ## 5. How much did Spot save?

    Add the two Job lifetimes from creation to finish — including both startups and
    the pause — then apply both hourly quotes to that same amount of work:
    `gpu_hours = (first_seconds + resume_seconds) / 3600`,
    `saved_usd = gpu_hours * (on_demand_rate - spot_rate)`. This estimates the price
    difference for equal GPU time; an uninterrupted regular Job could finish in a
    different time. Storage is excluded.
    """)
    return


@app.cell
def _(
    batch,
    before,
    drawn,
    first_job,
    folder,
    mo,
    os,
    regular_rate,
    remember_run,
    require_live,
    resume_job,
    run_live,
    run_name,
    save_summary,
    saved_report,
    spot_rate,
):
    if run_live.value:
        require_live("Save summary — writes summary.json to the bucket and locally")
        report = save_summary(
            batch,
            {"first": first_job, "resume": resume_job},
            before,
            drawn,
            spot_rate=float(spot_rate.value),
            regular_rate=float(regular_rate.value),
        )
        remember_run("3.2", os.getenv("COURSE_RUN_ID") or run_name.value, folder)
    else:
        report = saved_report
    _cost = report["cost"]
    mo.md(f"""
    | | Rate (USD/GPU-h) | Cost (USD) |
    |---|---:|---:|
    | Spot | {_cost['spot_usd_per_hour']} | {_cost['spot_usd_estimate']} |
    | On-demand | {_cost['on_demand_usd_per_hour']} | {_cost['on_demand_usd_estimate']} |
    | **Saved** | | **{_cost['saved_usd_estimate']}** |

    Basis: {_cost['basis']} · {report['completed']} of 25 pictures accounted for.
    """)
    return


@app.cell
def _(mo):
    mo.md("""
    ## Clean up

    Cancels this run's Jobs that haven't ended (the pausing worker and the resume
    Job — normally both already terminal). After a kernel restart, rerun live setup
    with the same run name first so this kernel knows the receipts again.
    """)
    return


@app.cell
def _(mo):
    cleanup_live = mo.ui.switch(
        value=False,
        label="Arm Clean up — calls the nebius CLI only (no Jobs started; usable anytime)",
    )
    cleanup_live
    return (cleanup_live,)


@app.cell
def _(cancel_and_wait, cleanup_live, first_job, mo, resume_job):
    mo.stop(
        not cleanup_live.value,
        mo.md(
            "⏸️ Clean up: skipped. Arm it with its own switch above — it cancels every "
            "Job of this run that hasn't ended, even after a failed run."
        ),
    )
    for _label, _job_id in {"first": first_job, "resume": resume_job}.items():
        print(_label, _job_id, cancel_and_wait(_job_id, _label))
    return


if __name__ == "__main__":
    app.run()
