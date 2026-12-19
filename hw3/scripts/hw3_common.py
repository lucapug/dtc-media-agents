"""Shared setup for the HW3 drivers (hw3/scripts/).

The drivers reuse the lesson code by import (sys.path to the three lesson code
dirs — lesson files stay untouched) and add the ONE thing the lessons don't have:
the Job submission injects HF_TOKEN via `--env` so the worker's Sana download is
authenticated (anonymous downloads throttle, and the download is billed as GPU
time). The printed command masks the token.

    from hw3_common import submit_group, current_spot_rate, Tee, ...
"""

import json
import shlex
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent  # hw3/scripts/ — the drivers
HW = SCRIPTS.parent  # hw3/
REPO = HW.parent
RUNS = HW / "runs"  # artifacts only: logs, state, judge results (gitignored)
RUNS.mkdir(exist_ok=True)

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HW))
for _rel in (
    "01-consistent-media-generation-on-serverless-gpus/code",
    "02-multi-agent-media-workflows/code",
    "03-batch-media-generation-at-scale/code",
):
    sys.path.insert(0, str(REPO / _rel))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(HW / ".env", override=True)

# Lesson code (imported, never copied): the HW3 flow is lesson 3.1's CLI flow.
from batch_jobs import (  # noqa: E402
    DISK_SIZE,
    PLATFORM,
    PRESET,
    TERMINAL,
    SpotBatch,
    cli,
    read_object,
    read_rows,
    wait_for_jobs,
    write_shard,
)
from spot_resume import (  # noqa: E402
    cancel_and_wait,
    drawn_order_ids,
    fingerprints,
    finished_time,
    job_info,
    picture_keys,
)

__all__ = [
    "RUNS",
    "HW",
    "REPO",
    "TERMINAL",
    "SpotBatch",
    "Tee",
    "cli",
    "submit_group",
    "current_spot_rate",
    "finished_time_safe",
    "read_object",
    "read_rows",
    "wait_for_jobs",
    "write_shard",
    "cancel_and_wait",
    "drawn_order_ids",
    "finished_time",
    "fingerprints",
    "job_info",
    "picture_keys",
]


class Tee:
    """Print to the console and keep every line, so the log can be saved as evidence."""

    def __init__(self):
        self.lines = []

    def write(self, s):
        sys.__stdout__.write(s)
        self.lines.append(s)

    def flush(self):
        sys.__stdout__.flush()

    def text(self):
        return "".join(self.lines)


def _masked(command: list[str], secrets: list[str]) -> list[str]:
    """Replace every secret value in a CLI command with *** before printing it."""
    out = []
    for part in command:
        for secret in secrets:
            if secret and secret in part:
                part = part.replace(secret, "***")
        out.append(part)
    return out


def submit_group(
    batch: SpotBatch,
    label: str,
    children: list[dict],
    *,
    hf_token: str | None = None,
    timeout: str = "20m",
) -> str:
    """Submit one group's CSV to the Module 1 worker and return the Job ID.

    Copy-adaptation of `batch_jobs.SpotBatch.submit` (lesson code stays untouched)
    with two HW3 differences: `--env HF_TOKEN=...` for authenticated model
    downloads, and a masked command print (the lesson's submit_once prints the
    full command, which would leak the token into the log).
    """
    shard = batch.folder / f"{label}.csv"
    if shard.exists() and read_rows(shard) != children:
        raise ValueError(f"{label} already has a different list of orders. Use a new run name.")
    write_shard(shard, children)
    worker_args = (
        f"/app/batch_inference.py --kids /inputs/kids.csv --n {len(children)} "
        f"--step text --step illustration --out /data/{batch.prefix}/{label} "
        f"--region {batch.region} --platform {PLATFORM} --preset {PRESET} --billing preemptible"
    )
    request = [
        "ai",
        "job",
        "create",
        "--parent-id",
        batch.project,
        "--name",
        f"{batch.run_id}-{label}",
        "--image",
        batch.worker,
        "--container-command",
        "python",
        "--args",
        worker_args,
        "--platform",
        PLATFORM,
        "--preset",
        PRESET,
        "--preemptible",
        "--follows-spot-price",
        "--disk-size",
        DISK_SIZE,
        "--timeout",
        timeout,
        "--restart-policy",
        "never",
        "--inject-file",
        f"{shard}:/inputs/kids.csv",
        "--volume",
        f"{batch.bucket_id}:/data:rw",
    ]
    if hf_token:
        request.extend(["--env", f"HF_TOKEN={hf_token}"])
    if batch.subnet:
        request.extend(["--subnet-id", batch.subnet])

    secrets = [hf_token] if hf_token else []
    receipt = batch.folder / f"{label}-job.json"
    name = request[request.index("--name") + 1]
    try:
        with receipt.open("x") as stream:
            stream.write(json.dumps({"name": name}))
    except FileExistsError:
        saved = json.loads(receipt.read_text())
        if "job_id" in saved:
            print(f"{label}: reusing Job {saved['job_id']} (receipt)")
            return saved["job_id"]
        project = request[request.index("--parent-id") + 1]
        job = json.loads(
            cli("ai", "job", "get-by-name", "--name", name, "--parent-id", project, "--format", "json")
        )
        job_id = job["metadata"]["id"]
    else:
        command = [*request, "--async", "--format", "json"]
        print(shlex.join(["nebius", *_masked(command, secrets)]), flush=True)
        operation = json.loads(cli(*command))
        job_id = operation["resource_id"]
    temporary = receipt.with_suffix(".tmp")
    temporary.write_text(json.dumps({"name": name, "job_id": job_id}))
    temporary.replace(receipt)
    return job_id


def current_spot_rate(region: str = "eu-north1", gpu: str = "h100", fallback: float = 2.276) -> float:
    """Read today's H100 spot price from Nebius's public endpoint (no auth needed)."""
    import urllib.request

    try:
        with urllib.request.urlopen(  # noqa: S310 - fixed https URL
            "https://api.nebius.cloud/billing/v1alpha1/spot-price", timeout=15
        ) as response:
            items = json.load(response).get("items") or []
        matches = []
        for item in items:
            blob = json.dumps(item).lower()
            if region in blob and gpu in blob:
                price = (item.get("price") or {}).get("value")
                if price is not None:
                    matches.append((item.get("effectiveTime") or "", float(price)))
        if matches:
            rate = max(matches)[1]  # the latest effective price
            print(f"Current spot rate for {gpu} in {region}: {rate} USD/h")
            return rate
    except Exception as exc:  # the endpoint is a convenience, not a dependency
        print(f"spot-rate lookup failed ({exc}); using fallback {fallback} USD/h")
    return fallback


def finished_time_safe(batch: SpotBatch, label: str, job: dict, *, fallback_key: str | None = None):
    """`spot_resume.finished_time` with one guard: operation entries can lack a
    `description` key, and the lesson's direct indexing (`op["description"]`)
    raises KeyError there — which killed the first full-run attempt right after
    the cancellation of g1."""
    from datetime import datetime

    status = job["status"]
    if status.get("finished_at"):
        return datetime.fromisoformat(status["finished_at"])
    if status["state"] in {"CANCELLED", "CANCELED"}:
        ops = json.loads(
            cli(
                "ai",
                "job",
                "operation",
                "list",
                "--resource-id",
                job["metadata"]["id"],
                "--format",
                "json",
            )
        )
        for op in ops.get("operations", []):
            if op.get("description", "").lower() == "cancel job" and op.get("finished_at"):
                return datetime.fromisoformat(op["finished_at"])
    if fallback_key is not None:
        obj = batch.s3.head_object(Bucket=batch.bucket, Key=f"{batch.prefix}/{fallback_key}")
        return obj["LastModified"]
    raise ValueError(f"No finish time is available for Job {label}.")
