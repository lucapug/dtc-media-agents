"""HW2 Q2 + Q3 — images from a Job, and the cost per image.

Section 2 of 03-gpu-tools with the homework idea (Leo, 9, red bicycle), run live.
Modifications, exactly what the homework asks:
- the first line of `job_instructions` now asks for 6 different prompts
  (the tool takes at most MAX_OPTIONS = 4: the first call gets a ModelRetry);
- `seconds` is exposed as a global (the homework has us print it for Q3).

    .venv/bin/python hw2/runs/q2_q3_job.py
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from run_common import RUNS, Tee

tee = Tee()
sys.stdout = tee

import nebius_serverless as ns  # noqa: E402
from gpu_utils import add_cost, costs, print_costs, s3  # noqa: E402
from agent_utils import NamedCallback, lesson_model  # noqa: E402
from pydantic_ai import Agent, ModelRetry  # noqa: E402

HW_SPOT_H100 = 2.07  # the H100 spot price the homework fixes for Q3

# the homework's idea, verbatim (replaces Emma's)
IDEA = (
    "Leo's birthday card. Leo, 9, wished for a red bicycle. Show the bicycle with a big bow "
    "on its handlebars, on a green lawn on a sunny morning, with balloons tied to a fence "
    "behind it, in a whimsical children's-book style. "
    "No people, no faces, no text, no logos."
)
KEYFRAME_SIZE = (832, 480)

WORKER_IMAGE = "docker.io/mnrozhkov/santa-worker:v0.1.0"  # the Module 1 worker: Sana and Wan2.2
BUCKET = os.environ.get("BUCKET")
assert BUCKET, "Set BUCKET in .env to your bucket from Module 1 (the name only, no s3://)"

FINAL = {"COMPLETED", "FAILED", "ERROR", "CANCELLED"}  # a Job in one of these states won't change
jobs = []  # every Job this run created
options = []  # (path, prompt) of every keyframe option the Jobs made, for the gallery

MAX_OPTIONS = 4

seconds = None  # exposed for Q3: how long the Job(s) ran, billed in full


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
    global seconds  # the homework has us print this value for Q3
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
                f"{(Path.cwd() / 'job_gen.py').resolve()}:/job/job_gen.py",
                f"{request.resolve()}:/job/request.json",
            ],
        ).create()
        jobs.append(job)
        job.wait()  # asks Nebius for the Job's state until it ends
        if not preempted(job):
            break
        print(f"Job {job.id} was preempted: creating it once more")
    seconds = time.monotonic() - started  # both Jobs, if there were two: both are billed
    if job.status != "COMPLETED":
        raise RuntimeError(f"Job {job.id} ended {job.status}: see nebius ai job logs {job.id}")

    # Copy the images and metrics.json from the bucket, and record the cost
    files = [f"image-{i}.png" for i in range(len(prompts))]
    for f in [*files, "metrics.json"]:
        s3("cp", f"s3://{BUCKET}/jobs/{name}/{f}", str(local / f))
    metrics = json.loads((local / "metrics.json").read_text())
    add_cost(f"images job {job.id[-6:]}", seconds, HW_SPOT_H100, gen_s=sum(metrics["latency_s"]))
    paths = [str(local / f) for f in files]
    options.extend(zip(paths, prompts, strict=True))
    return paths


job_instructions = """
You make keyframe options for an animated Christmas card, based on the idea the user gives you.

Write 6 different prompts for the idea and generate them with one call to
generate_keyframe_options. The call runs a GPU Job that takes several minutes
and costs money: call it only once.

Answer with the paths it returned.
""".strip()

job_agent = Agent(
    name="job_agent",
    model=lesson_model(),
    tools=[generate_keyframe_options],
    output_type=list[str],
    instructions=job_instructions,
)


def cancel_job(job) -> bool:
    """Cancel the Job if it hasn't ended. Returns whether it was cancelled."""
    job.get(quiet=True)  # the Job's state now
    if job.status in FINAL:
        return False
    job.cancel()
    return True


async def main():
    start_s2 = time.monotonic()
    try:
        result = await job_agent.run(IDEA, event_stream_handler=NamedCallback(job_agent))
    finally:
        for job in jobs:
            cancel_job(job)  # whatever happens to the agent, no Job of this run keeps running
    print(f"Took {time.monotonic() - start_s2:.0f} s. Option paths:\n{result.output}")


asyncio.run(main())

# --- Q2: len(options) after the run ------------------------------------------
# --- Q3: the cost of one image, with the homework's formula ------------------
paths = [p for p, _ in options]
job_cost = seconds / 3600 * HW_SPOT_H100
cost_per_image = job_cost / len(paths) if paths else float("nan")
print_costs()
print(f"len(options) = {len(paths)}")
print(f"seconds = {seconds:.1f}")
print(f"job_cost = {seconds:.1f} / 3600 * 2.07 = {job_cost:.4f} USD")
print(f"cost_per_image = {cost_per_image:.4f} USD")

calls = tee.tool_calls()
summary = {
    "question": "Q2 — len(options) after the run / Q3 — cost per image",
    "answer_q2": len(paths),
    "answer_q3_usd": round(cost_per_image, 4),
    "job_cost_usd": round(job_cost, 4),
    "seconds": round(seconds, 1) if seconds else None,
    "tool_calls": calls,
    "costs": [{"item": c["item"], "seconds": c["seconds"], "usd": c["usd"]} for c in costs],
}
(RUNS / "q2_q3_summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
