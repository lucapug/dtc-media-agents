"""HW2 Learning in Public — the agent works for the HW1 idea: Nonna's Sunday lunch.

The Job agent of 03-gpu-tools makes 4 keyframe options, then the judge of
04-judge-loop (pinned to MODEL_NAME) reviews each against OUR brief. The post
reports what the judge caught or missed on the grandmother idea.

    .venv/bin/python hw2/runs/lip_nonna.py
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from run_common import RUNS, Tee, HW

tee = Tee()
sys.stdout = tee

import nebius_serverless as ns  # noqa: E402
from gpu_utils import add_cost, costs, print_costs, s3  # noqa: E402
from agent_utils import MODEL_NAME, NamedCallback, lesson_model, token_factory_model  # noqa: E402
from pydantic import BaseModel, model_validator  # noqa: E402
from pydantic_ai import Agent, BinaryContent, ModelRetry  # noqa: E402
from typing import Literal  # noqa: E402

HW_SPOT_H100 = 2.07

# The HW1 idea, as a 2.4-style brief: what the card must show and must not show
BRIEF = """
Idea: Nonna's Sunday lunch. Nonna, 70, rolls fresh pasta in her sunny Italian
kitchen, in a warm whimsical children's-book style

Must show: the grandmother with a rolling pin, flour on the wooden table,
a bowl of eggs
Must not show: readable text or letters, logos or brand names
""".strip()

IDEA = (
    "Nonna's Sunday lunch card. Nonna, 70, rolls fresh pasta in her sunny Italian kitchen. "
    "Show the grandmother rolling pasta dough with a rolling pin, flour dusted on the wooden "
    "table, a bowl of eggs and a pot of Sunday sauce on the stove, in a whimsical "
    "children's-book style. No readable text, no logos."
)

# --- the Job tool of section 2 (verbatim, MAX_OPTIONS = 4) --------------------
WORKER_IMAGE = "docker.io/mnrozhkov/santa-worker:v0.1.0"
BUCKET = os.environ.get("BUCKET")
assert BUCKET, "Set BUCKET in .env"
KEYFRAME_SIZE = (832, 480)
FINAL = {"COMPLETED", "FAILED", "ERROR", "CANCELLED"}
jobs = []
options = []
MAX_OPTIONS = 4
seconds = None


def preempted(job) -> bool:
    details = job.record["status"].get("state_details") or {}
    return job.status == "ERROR" and details.get("code") == "Preempted"


def generate_keyframe_options(prompts: list[str]) -> list[str]:
    """
    Generate one image per prompt with sana, all in one GPU Job, and return their paths.
    Send 2 to 4 different prompts for the same idea.
    The Job starts a GPU, loads the model once, makes the images and stops by itself.
    It takes several minutes.
    """
    global seconds
    if not 1 <= len(prompts) <= MAX_OPTIONS:
        raise ModelRetry(f"Send between 1 and {MAX_OPTIONS} prompts.")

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
    hf_env = {"HF_TOKEN": os.environ["HF_TOKEN"]} if os.environ.get("HF_TOKEN") else {}
    for attempt in (1, 2):
        job = ns.Job(
            name=f"{name}-{attempt}",
            image=WORKER_IMAGE,
            command=["python", "/job/job_gen.py", "/job/request.json"],
            gpu="h100",
            pricing="spot",
            timeout="1h",
            disk="500Gi",
            volumes=[f"s3://{BUCKET}:/data"],
            env=hf_env,
            inject_files=[
                f"{(Path.cwd() / 'job_gen.py').resolve()}:/job/job_gen.py",
                f"{request.resolve()}:/job/request.json",
            ],
        ).create()
        jobs.append(job)
        job.wait()
        if not preempted(job):
            break
        print(f"Job {job.id} was preempted: creating it once more")
    seconds = time.monotonic() - started
    if job.status != "COMPLETED":
        raise RuntimeError(f"Job {job.id} ended {job.status}: see nebius ai job logs {job.id}")

    files = [f"image-{i}.png" for i in range(len(prompts))]
    for f in [*files, "metrics.json"]:
        s3("cp", f"s3://{BUCKET}/jobs/{name}/{f}", str(local / f))
    metrics = json.loads((local / "metrics.json").read_text())
    add_cost(f"images job {job.id[-6:]}", seconds, HW_SPOT_H100, gen_s=sum(metrics["latency_s"]))
    paths = [str(local / f) for f in files]
    options.extend(zip(paths, prompts, strict=True))
    return paths


def cancel_job(job) -> bool:
    job.get(quiet=True)
    if job.status in FINAL:
        return False
    job.cancel()
    return True


job_instructions = """
You make keyframe options for an animated card, based on the idea the user gives you.

Write 4 different prompts for the idea and generate them with one call to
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


# --- the judge of 04-judge-loop, pinned to MODEL_NAME, with OUR brief ---------
class Review(BaseModel):
    verdict: Literal["PASS", "RETRY"]
    problems: list[str]
    fix: str

    @model_validator(mode="after")
    def retry_says_what_to_change(self):
        if self.verdict == "RETRY" and not (self.problems and self.fix.strip()):
            raise ValueError("A RETRY needs at least one problem and a fix for the prompt.")
        return self


image_judge = Agent(
    model=token_factory_model(MODEL_NAME),
    name="image_judge",
    output_type=Review,
    instructions=f"""
    You review keyframes for an animated card. Compare the image with the brief:

    {BRIEF}

    PASS only if everything in "Must show" is clearly visible and nothing
    from "Must not show" is in the image. Otherwise RETRY: list the problems
    and say how to change the image prompt to fix them.
    """.strip(),
)


def image_content(path: Path) -> BinaryContent:
    return BinaryContent(data=path.read_bytes(), media_type=f"image/{path.suffix[1:]}")


async def main():
    # 1) the Job agent makes 4 options for Nonna
    start = time.monotonic()
    try:
        result = await job_agent.run(IDEA, event_stream_handler=NamedCallback(job_agent))
    finally:
        for job in jobs:
            cancel_job(job)
    print(f"Took {time.monotonic() - start:.0f} s. Option paths:\n{result.output}")

    # 2) the judge reviews every option against OUR brief
    verdicts = {}
    for path, prompt in options:
        run = await image_judge.run(["Review this image.", image_content(Path(path))])
        verdicts[path] = {
            "verdict": run.output.verdict,
            "problems": run.output.problems,
            "fix": run.output.fix,
            "prompt": prompt,
        }
        print(f"{path}: {run.output.verdict}  problems: {run.output.problems}")

    passed = [p for p, v in verdicts.items() if v["verdict"] == "PASS"]
    print(f"Judge PASS on {len(passed)} of {len(verdicts)} options")
    print_costs()

    # 3) copy the assets for the post
    assets = RUNS / "lip-assets"
    assets.mkdir(exist_ok=True)
    for path, v in verdicts.items():
        s3_name = Path(path).name
        (assets / s3_name).write_bytes(Path(path).read_bytes())

    summary = {
        "question": "Learning in Public — Nonna's Sunday lunch",
        "brief": BRIEF,
        "job_seconds": seconds,
        "options": verdicts,
        "passes": len(passed),
    }
    (RUNS / "lip_nonna_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


asyncio.run(main())
