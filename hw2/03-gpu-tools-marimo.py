import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="2.3 · GPU Tools (marimo)")


@app.cell
def _(mo):
    mo.md("""
    # 2.3 · Starting and Stopping GPUs from the Agent — marimo edition

    Marimo port of `03-gpu-tools.ipynb` (suffix `-marimo` to tell them apart). Follows the
    official notebook and [03-gpu-tools.md](../03-gpu-tools.md) section by section.

    Differences from the official `.ipynb`:

    - A `run_live` switch guards every cell that starts GPUs, calls the `nebius` CLI or
      builds the Token Factory model. Offline (switch OFF) the notebook is **cost-free**
      and safe for `marimo export html`.
    - The gallery is marimo-native (`agent_utils.show_gallery` is IPython-only).
    - Prices are prefilled with the H100 spot measured on 2026-12-03 — **set them to
      today's price before a live run**.

    Run this notebook in `code/`, next to `gen.py`, `agent_utils.py`, `gpu_utils.py`,
    `job_gen.py`. Needs: your `nebius` CLI profile and the AWS CLI (Module 1), and
    `BUCKET` in `.env`.

    From here on we make one card: Emma's animated Christmas card from 1.4. The agent
    starts its own GPUs: first a Sana Endpoint (section 1), then a GPU Job (section 2).

    **You're done when**

    - the tool calls show `start_endpoint` → `generate_image` → `stop_endpoint`;
    - after the run, our code has stopped the Endpoint, and the **Clean up** cell leaves
      no `agent-...` Endpoint;
    - the Job agent makes keyframe options in one Job, the gallery shows each option
      with its prompt, and nothing is left running.

    ⚠️ **This lesson starts GPUs.** Run the **Clean up** cell at the end, even after a
    failed run, and check that nothing is `RUNNING`.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## 0. Setup
    """)


@app.cell
def _():
    import os
    import sys
    import time
    from datetime import datetime
    from pathlib import Path
    from typing import Literal

    import dotenv
    import marimo as mo

    NB_DIR = Path(__file__).parent
    CODE = NB_DIR if (NB_DIR / "gpu_utils.py").is_file() else NB_DIR / "code"
    sys.path.insert(0, str(CODE))
    # .env before importing gpu_utils: it reads S3_ENDPOINT_URL at import time
    dotenv.load_dotenv(CODE / ".env", override=True)

    import nebius_serverless as ns

    from gpu_utils import add_cost, nebius, print_costs, s3

    return (
        CODE,
        Literal,
        Path,
        add_cost,
        datetime,
        mo,
        nebius,
        ns,
        os,
        print_costs,
        s3,
        sys,
        time,
    )


@app.cell
def _(CODE):
    for _f in ("gen.py", "agent_utils.py", "gpu_utils.py", "job_gen.py"):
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
        ("NEBIUS_API_KEY", "Token Factory model with fallbacks"),
        ("BUCKET", "Object Storage for Jobs (section 2, name only, no s3://)"),
        ("S3_ENDPOINT_URL", "optional: only if the bucket is not in eu-north1"),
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

    The CLI checks later in this notebook verify the rest — they run only in live mode.
    """)


@app.cell
def _(mo):
    mo.md("""
    ### The card

    Emma's row from Module 1's `kids.csv`: she is 7 and wished for a telescope. The idea
    follows the illustration prompt from 1.4: the gift in the snow, no people and no
    text, because the image becomes a video later. The keyframe has the video's shape,
    832×480, so the video model doesn't crop it.
    """)


@app.cell
def _():
    # HW2: the homework replaces Emma's idea with this one (Leo, 9, red bicycle)
    IDEA = (
        "Leo's birthday card. Leo, 9, wished for a red bicycle. Show the bicycle with a big bow "
        "on its handlebars, on a green lawn on a sunny morning, with balloons tied to a fence "
        "behind it, in a whimsical children's-book style. "
        "No people, no faces, no text, no logos."
    )
    KEYFRAME_SIZE = (832, 480)  # the video's shape (Wan2.2 in 1.4): nothing gets cropped later
    return IDEA, KEYFRAME_SIZE


@app.cell
def _(mo):
    mo.md("""
    ### Prices

    USD per hour, GPU only. The values below are the spot prices measured on
    2026-12-03 — check today's before you run:

    - regular: https://docs.nebius.com/compute/resources/pricing
    - spot: https://docs.nebius.com/signup-billing/spot-prices
    """)


@app.cell
def _():
    # HW2 Q3 fixes the H100 spot price at 2.07 USD/h for the cost-per-image formula
    SANA_ENDPOINT_PRICE = 2.07  # H100, spot — the homework's fixed price
    JOB_GPU_PRICE = 2.07  # H100, spot — the homework's fixed price
    return JOB_GPU_PRICE, SANA_ENDPOINT_PRICE


@app.cell
def _(mo):
    mo.md("""
    ### Live switch

    ⚠️ **Live mode starts real GPUs and bills real money.** Offline, every GPU cell
    stops with a note. Before flipping it ON: `nebius` CLI profile working, AWS CLI
    working, `BUCKET` in `.env`, prices above set to today's. After the run: the
    **Clean up** cell, then `nebius ai endpoint list` / `nebius ai job list` — nothing
    `RUNNING`.
    """)


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — starts GPU Endpoints and Jobs (costs money, takes minutes)",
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
def _(mo, nebius, os, require_live, s3):
    import shutil

    require_live("Pre-flight CLI checks (calls nebius/aws — read-only)")
    results = []

    if shutil.which("nebius") is None:
        results.append(("nebius CLI", "NOT FOUND in PATH"))
    else:
        try:
            nebius("ai", "endpoint", "list")
            results.append(("nebius CLI", "OK (profile works)"))
        except RuntimeError as e:
            results.append(("nebius CLI", f"ERROR: {str(e)[:80]}"))

    bucket = os.getenv("BUCKET")
    if shutil.which("aws") is None:
        results.append(("aws CLI", "NOT FOUND in PATH"))
    elif not bucket:
        results.append(("aws CLI + bucket", "skip: BUCKET missing in .env"))
    else:
        try:
            s3("ls", f"s3://{bucket}/")
            results.append((f"bucket {bucket}", "OK (reachable)"))
        except Exception as e:
            results.append((f"bucket {bucket}", f"ERROR: {str(e)[:80]}"))

    cli_rows = "\n".join(f"| {n} | {st} |" for n, st in results)
    mo.md(f"""
    ### Pre-flight CLI (live, read-only)

    | Check | Status |
    |---|---|
    {cli_rows}

    All OK → go; fix the MISSING first otherwise.
    """)


@app.cell
def _(require_live):
    from pydantic_ai import Agent

    from agent_utils import NamedCallback, lesson_model

    require_live("Token Factory model with fallbacks (needs NEBIUS_API_KEY)")
    model = lesson_model()
    return Agent, NamedCallback, model


@app.cell
def _(mo):
    mo.md("""
    ## 1. An Endpoint the agent starts and stops

    `nebius_serverless` creates and manages Endpoints from Python, with your `nebius`
    CLI profile from Module 1. Two tools for the agent: it decides **when** to start and
    stop the Endpoint; our code decides everything else — container image, GPU, disk,
    token. The agent can only name the model, and the only name it may use is `sana`.

    `endpoints` holds every Endpoint the run created, as soon as Nebius accepts it,
    before the model is ready — so our code can always find it and delete it.
    """)


@app.cell
def _(Literal, datetime, ns, os, time):
    SANA_MODEL = "Efficient-Large-Model/Sana_1600M_1024px_diffusers"

    endpoints = {}  # model -> ns.Endpoint, every Endpoint this run created
    running_since = {}  # model -> when it last started, for its cost

    def start_endpoint(model: Literal["sana"]) -> str:
        """
        Start a GPU endpoint for the model and wait until it's ready.
        sana generates images. It takes several minutes. A running endpoint is reused.
        """
        endpoint = endpoints.get(model)
        if endpoint is None:
            name = f"agent-sana-{datetime.now():%Y%m%d-%H%M%S}"
            # Authenticated HF downloads (fine-grained read token from .env): our code
            # passes it to the workload, the agent never sees it. Optional but speeds up
            # cold starts when HF throttles anonymous downloads.
            endpoint_env = {"HF_TOKEN": os.environ["HF_TOKEN"]} if os.environ.get("HF_TOKEN") else {}
            endpoint = ns.Endpoint(
                name=name,
                image="cr.eu-north1.nebius.cloud/e00gw2b7v3pxetvpy7/sana-serve:d315ae1",
                port=8000,
                gpu="h100",
                pricing="spot",  # cheaper, but Nebius can take the GPU back: then it stops
                disk="500Gi",
                shm="16Gi",
                env=endpoint_env,
            ).create()  # token auth: the library makes the token, the agent never sees it
            endpoints[model] = endpoint
            running_since[model] = time.monotonic()
            print(f"Created {name}: {endpoint.id}")
        elif model not in running_since:
            endpoint.start()  # this run stopped it: start it again
            running_since[model] = time.monotonic()

        # RUNNING means the container started. Ready when it answers on /v1/models
        endpoint.wait("30m", probe="/v1/models")
        if endpoint.status != "RUNNING":
            raise RuntimeError(f"The {model} endpoint is {endpoint.status}: check its logs")
        return f"The {model} endpoint is ready"

    return SANA_MODEL, endpoints, running_since, start_endpoint


@app.cell
def _(Literal, SANA_ENDPOINT_PRICE, add_cost, endpoints, running_since, time):
    def record_cost(model: str) -> None:
        """Add the time since the endpoint last started to the costs."""
        started = running_since.pop(model, None)
        if started is not None:
            add_cost(f"{model} endpoint", time.monotonic() - started, SANA_ENDPOINT_PRICE)

    def stop_endpoint(model: Literal["sana"]) -> str:
        """
        Stop the GPU endpoint for the model. Call it as soon as you don't need that model.
        start_endpoint starts it again.
        """
        if model not in running_since:
            return f"The {model} endpoint isn't running"
        endpoints[model].stop()
        endpoints[model].wait("10m", until="stopped")
        record_cost(model)
        return f"The {model} endpoint is stopped"

    def stop_endpoints() -> None:
        """Stop every Endpoint this run started that is still running. They stay in the
        project, stopped: no GPU billing, and the Clean up cell deletes them."""
        for model in list(running_since):
            stop_endpoint(model)

    def delete_endpoints() -> None:
        """Delete every Endpoint this run created, stopped or not."""
        for model in list(endpoints):
            record_cost(model)  # if it's still running
            endpoints.pop(model).delete()

    return delete_endpoints, stop_endpoint, stop_endpoints


@app.cell
def _(SANA_MODEL, endpoints, running_since):
    from gen import ImageGenerator

    from pydantic_ai import ModelRetry

    images = []  # (path, prompt) of every image the Endpoint made, for the gallery

    def running_endpoint(model: str):
        if model not in running_since:
            raise ModelRetry(
                f"The {model} endpoint isn't running. Call start_endpoint('{model}') first."
            )
        return endpoints[model]

    def generate_image(prompt: str) -> str:
        """
        Generate an image with the sana endpoint, save it and return the path.
        """
        endpoint = running_endpoint("sana")
        generator = ImageGenerator(endpoint.url, SANA_MODEL, token=endpoint.token, size="832x480")
        path = generator.generate_image_tool(prompt)
        images.append((path, prompt))
        return path

    return ModelRetry, generate_image, images


@app.cell
def _(Agent, generate_image, model, start_endpoint, stop_endpoint):
    media_instructions = """
    You make the keyframe for an animated Christmas card, based on the idea the user gives you.

    You run the image model on a GPU endpoint. It costs money while it runs.
    Start the sana endpoint, generate the image and stop the endpoint
    as soon as you have it.

    Answer with the path of the keyframe.
    """.strip()

    media_agent = Agent(
        name="media_agent",
        model=model,
        tools=[
            start_endpoint,
            stop_endpoint,
            generate_image,
        ],
        instructions=media_instructions,
    )
    media_agent
    return (media_agent,)


@app.cell
def _(mo):
    def gallery(items, width=240):
        """Show (path, caption) items side by side: marimo-native replacement for
        agent_utils.show_gallery, which is IPython-only."""
        if not items:
            return mo.md("(no images in this run)")
        return mo.hstack(
            [
                mo.vstack([mo.image(src=path, width=width), mo.plain_text(caption)])
                for path, caption in items
            ],
            wrap=True,
        )

    return (gallery,)


@app.cell
async def _(
    IDEA,
    NamedCallback,
    media_agent,
    mo,
    require_live,
    stop_endpoints,
):
    require_live("Section 1 run — starts an H100 Endpoint (minutes + USD)")
    try:
        result_s1 = await media_agent.run(IDEA, event_stream_handler=NamedCallback(media_agent))
    finally:
        stop_endpoints()  # whatever happens to the agent, our code stops its Endpoints
    mo.md(f"""Keyframe path:\n```\n{result_s1.output}\n```""")


@app.cell
def _(gallery, images):
    gallery(images)


@app.cell
def _(mo):
    mo.md("""
    ### What it cost, and what's left

    The stop recorded how long the Endpoint ran. An Endpoint only knows its total time,
    so `start + load` and `generation` show `-`.
    """)


@app.cell
def _(print_costs):
    print_costs()


@app.cell
def _(require_live):
    # The Endpoint is stopped but still exists; this lists every agent-... Endpoint via the CLI.
    require_live("agent-... endpoint list (nebius CLI)")
    from gpu_utils import agent_endpoints

    print(agent_endpoints())


@app.cell
def _(mo):
    mo.md("""
    ## 2. Jobs: keyframe options in one Job

    A Job runs `job_gen.py` on the Module 1 worker image, which has Sana. It loads Sana
    once, makes one image per prompt, writes them to your bucket and stops. `jobs` holds
    every Job the run created; `options` every keyframe option, for the gallery.
    """)


@app.cell
def _(os, require_live):
    require_live("Section 2 setup — needs BUCKET in .env (the guide's Setup)")
    WORKER_IMAGE = "docker.io/mnrozhkov/santa-worker:v0.1.0"  # the Module 1 worker: Sana and Wan2.2
    BUCKET = os.environ.get("BUCKET")
    assert BUCKET, "Set BUCKET in .env to your bucket from Module 1 (the name only, no s3://)"

    FINAL = {"COMPLETED", "FAILED", "ERROR", "CANCELLED"}  # a Job in one of these states won't change
    jobs = []  # every Job this run created
    options = []  # (path, prompt) of every keyframe option the Jobs made, for the gallery
    return BUCKET, FINAL, WORKER_IMAGE, jobs, options


@app.cell
def _(
    BUCKET,
    CODE,
    JOB_GPU_PRICE,
    KEYFRAME_SIZE,
    ModelRetry,
    Path,
    WORKER_IMAGE,
    add_cost,
    datetime,
    jobs,
    ns,
    options,
    os,
    s3,
    time,
):
    import json

    MAX_OPTIONS = 4
    seconds_captured = {}  # HW2 Q3: the tool keeps the Job's run time here

    def preempted(job) -> bool:
        """Whether the Job ended in ERROR because Nebius took the spot GPU back."""
        details = job.record["status"].get("state_details") or {}
        return job.status == "ERROR" and details.get("code") == "Preempted"

    def generate_keyframe_options(prompts: list[str]) -> list[str]:
        """
        Generate one image per prompt with sana, all in one GPU Job, and return their paths.
        Send 2 to 4 different prompts for the same idea.
        The Job starts a GPU, loads the model once, makes the images and stops by itself.
        It takes several minutes.
        """
        if not 1 <= len(prompts) <= MAX_OPTIONS:
            raise ModelRetry(f"Send between 1 and {MAX_OPTIONS} prompts.")

        # What job_gen.py makes, and where in the bucket it writes the images
        name = f"images-{datetime.now():%Y%m%d-%H%M%S}"
        local = Path("out/jobs") / name
        local.mkdir(parents=True, exist_ok=True)
        request = local / "request.json"
        width, height = KEYFRAME_SIZE
        request.write_text(
            json.dumps(
                {
                    "kind": "images",
                    "prompts": prompts,
                    "width": width,
                    "height": height,
                    "out": f"/data/jobs/{name}",
                }
            )
        )

        started = time.monotonic()
        # authenticated HF downloads inside the worker (fine-grained read token from .env):
        # our code passes it to the Job, the agent never sees it
        hf_env = {"HF_TOKEN": os.environ["HF_TOKEN"]} if os.environ.get("HF_TOKEN") else {}
        for attempt in (1, 2):  # a second Job only if Nebius took the GPU back
            job = ns.Job(
                name=f"{name}-{attempt}",
                image=WORKER_IMAGE,
                command=["python", "/job/job_gen.py", "/job/request.json"],
                gpu="h100",
                pricing="spot",  # cheaper, but Nebius can take the GPU back: see below
                timeout="1h",  # if anything hangs, the Job stops anyway
                disk="500Gi",
                volumes=[f"s3://{BUCKET}:/data"],
                env=hf_env,
                inject_files=[
                    f"{CODE / 'job_gen.py'}:/job/job_gen.py",
                    f"{request.resolve()}:/job/request.json",
                ],
            ).create()
            jobs.append(job)
            job.wait()  # asks Nebius for the Job's state until it ends
            if not preempted(job):
                break
            print(f"Job {job.id} was preempted: creating it once more")
        seconds = time.monotonic() - started  # both Jobs, if there were two: both are billed
        seconds_captured["q3"] = seconds  # HW2 Q3: print this value after the run
        if job.status != "COMPLETED":
            raise RuntimeError(f"Job {job.id} ended {job.status}: see nebius ai job logs {job.id}")

        # Copy the images and metrics.json from the bucket, and record the cost
        files = [f"image-{i}.png" for i in range(len(prompts))]
        for f in [*files, "metrics.json"]:
            s3("cp", f"s3://{BUCKET}/jobs/{name}/{f}", str(local / f))
        metrics = json.loads((local / "metrics.json").read_text())
        add_cost(f"images job {job.id[-6:]}", seconds, JOB_GPU_PRICE, gen_s=sum(metrics["latency_s"]))
        paths = [str(local / f) for f in files]
        options.extend(zip(paths, prompts, strict=True))
        return paths

    return (generate_keyframe_options,)


@app.cell
def _(Agent, generate_keyframe_options, model):
    # HW2 Q2: asks for 6 prompts (> MAX_OPTIONS = 4) to see the ModelRetry
    job_instructions = """
    You make keyframe options for an animated Christmas card, based on the idea the user gives you.

    Write 6 different prompts for the idea and generate them with one call to
    generate_keyframe_options. The call runs a GPU Job that takes several minutes
    and costs money: call it only once.

    Answer with the paths it returned.
    """.strip()

    job_agent = Agent(
        name="job_agent",
        model=model,
        tools=[generate_keyframe_options],
        output_type=list[str],
        instructions=job_instructions,
    )
    job_agent
    return (job_agent,)


@app.cell
def _(FINAL):
    def cancel_job(job) -> bool:
        """Cancel the Job if it hasn't ended. Returns whether it was cancelled."""
        job.get(quiet=True)  # the Job's state now
        if job.status in FINAL:
            return False
        job.cancel()
        return True

    return (cancel_job,)


@app.cell
async def _(
    IDEA,
    NamedCallback,
    cancel_job,
    job_agent,
    jobs,
    mo,
    options,
    require_live,
    seconds_captured,
    time,
):
    require_live("Section 2 run — starts a spot H100 Job (several minutes + USD)")
    start_s2 = time.monotonic()
    try:
        result_s2 = await job_agent.run(IDEA, event_stream_handler=NamedCallback(job_agent))
    finally:
        for job in jobs:
            cancel_job(job)  # whatever happens to the agent, no Job of this run keeps running
    # HW2 Q2 + Q3: how many images the Jobs made, and what one image cost
    paths_s2 = [p for p, _ in options]
    job_seconds = seconds_captured.get("q3", 0)
    job_cost = job_seconds / 3600 * 2.07
    print(f"HW2 Q2: len(options) = {len(paths_s2)}")
    print(
        f"HW2 Q3: seconds = {job_seconds:.1f} → job_cost = {job_cost:.4f}, "
        f"cost_per_image = {job_cost / len(paths_s2) if paths_s2 else 0:.4f} USD"
    )
    mo.md(
        f"""Took {time.monotonic() - start_s2:.0f} s. Option paths:\n```\n{result_s2.output}\n```"""
    )


@app.cell
def _(gallery, options):
    gallery(options)


@app.cell
def _(mo):
    mo.md("""
    ### What it cost

    The Job's line splits its time: `generation` is Sana's time for all the images
    (from `metrics.json`); `start + load` is the rest, paid once for all the options —
    the fixed cost F of 1.5. In real money for this project (2026-12-03): one four-option
    Job ran 210 s, of which 202 s were start + load.
    """)


@app.cell
def _(print_costs):
    print_costs()


@app.cell
def _(mo):
    mo.md("""
    ## Clean up

    Cancelling and deleting don't happen at once: Nebius accepts the request and the
    resource stays in the list (`DELETING` / `CANCELLING`) until it's done, and refuses
    a second operation with `operation conflict`. These helpers check every 15 s for up
    to 10 minutes instead of raising:

    - `delete_endpoints()` — the Endpoints this kernel knows, with their cost;
    - `delete_agent_endpoints()` — every other `agent-...` Endpoint (e.g. left by a
      kernel restart), until none is left;
    - `delete_unfinished_jobs(...)` — the Jobs of this run that haven't ended.

    A Job that ended stays: it doesn't bill, and its logs are still there. If something
    is still there after 10 minutes, run the cell again a few minutes later. Then check
    in a terminal that nothing is `RUNNING`:

    ```bash
    nebius ai endpoint list
    nebius ai job list
    ```
    """)


@app.cell
def _(mo):
    cleanup_live = mo.ui.switch(
        value=False,
        label="Arm Clean up — calls the nebius CLI only (no GPUs started; usable anytime)",
    )
    cleanup_live
    return (cleanup_live,)


@app.cell
def _(cleanup_live, delete_endpoints, jobs, mo):
    from gpu_utils import delete_agent_endpoints, delete_unfinished_jobs

    mo.stop(
        not cleanup_live.value,
        mo.md(
            "⏸️ Clean up: skipped. Arm it with its own switch above — it deletes every "
            "agent-... Endpoint and unfinished Job of this run, even after a failed run."
        ),
    )
    delete_endpoints()  # the ones this kernel knows, with their cost
    delete_agent_endpoints()  # waits until no agent-... Endpoint is left
    delete_unfinished_jobs([job.id for job in jobs])


if __name__ == "__main__":
    app.run()
