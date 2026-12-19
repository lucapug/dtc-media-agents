"""HW3 driver: 200 orders, 8 groups of 25, two Spot H100 slots, one scripted
interruption with a replacement Job, all limits chosen before launch.

    .venv/bin/python hw3/runs/run.py --pilot   # 3 orders, no interrupt (~0.1 USD)
    .venv/bin/python hw3/runs/run.py           # the full run (~2.3 USD)

Limits (homework step 3): per-Job timeout 20m, wall deadline 120 min, budget
5.00 USD, acceptance floor 0.70 (checked by judge.py). If a limit stops the run,
no NEW Job is submitted and the reason lands in the state's `outcome`.

Choreography (full run): wave 1 submits g1+g2. As soon as g1 has 5 complete PNGs
in the bucket, it is cancelled, fingerprinted (the interruption checkpoint), and
`g1-resume` takes only the remaining orders. Groups g3..g8 then fill the two
slots. Peak parallel jobs stays at 2. Every submission is dry-run validated
first, and receipts make reruns reuse their Job instead of creating a new one.
"""

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from hw3_common import (
    HW,
    RUNS,
    TERMINAL,
    SpotBatch,
    Tee,
    cancel_and_wait,
    current_spot_rate,
    fingerprints,
    finished_time_safe,
    job_info,
    picture_keys,
    read_rows,
    submit_group,
    wait_for_jobs,
)

PILOT_SIZE = 3
GROUP_SIZE = 25
PARALLEL = 2
INTERRUPT_AFTER = 5  # complete PNGs in g1 before the cancel (homework: "a few pictures")
JOB_TIMEOUT = "20m"
DEADLINE_MIN = 120
BUDGET_USD = 5.0

tee = Tee()
sys.stdout = tee  # every printed line lands in the log written at the end


def now() -> str:
    return datetime.now(UTC).isoformat()


def save_state(path: Path, state: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n")
    temporary.replace(path)


def run(pilot: bool, run_id: str) -> None:
    if pilot:
        run_id = "hw3-pilot1"
    state_path = RUNS / ("pilot_state.json" if pilot else f"run_state_{run_id}.json")
    state = json.loads(state_path.read_text()) if state_path.exists() else {
        "run_id": run_id,
        "pilot": pilot,
        "spot_rate": None,
        "limits": {
            "job_timeout": JOB_TIMEOUT,
            "deadline_min": DEADLINE_MIN,
            "budget_usd": BUDGET_USD,
            "min_acceptance": 0.70,
        },
        "first_submit": None,
        "outcome": "",
        "job_ids": {},
        "groups": {},  # label -> {job_id, orders, state, seconds, gpu_usd}
        "peak_parallel_jobs": 0,
        "completed_before_interruption": [],
        "resume_assigned": [],
        "interrupted": False,
    }

    batch = SpotBatch(os.environ["BUCKET"], run_id=run_id)
    batch.show_account()
    if state["spot_rate"] is None:
        state["spot_rate"] = current_spot_rate()

    orders = read_rows(HW / "orders.csv")
    if pilot:
        assignments = {"pilot": orders[:PILOT_SIZE]}
    else:
        assignments = {
            f"g{i}": orders[start : start + GROUP_SIZE]
            for i, start in enumerate(range(0, len(orders), GROUP_SIZE), start=1)
        }
    hf_token = os.environ.get("HF_TOKEN")
    rate = state["spot_rate"]

    def submit(label: str) -> None:
        if state["first_submit"] is None:
            state["first_submit"] = now()
        # g1-resume's orders were decided by the interruption snapshot (state), the
        # other groups draw straight from the assignment table.
        orders = (state["groups"].get(label) or {}).get("orders") or assignments[label]
        job_id = submit_group(batch, label, orders, hf_token=hf_token, timeout=JOB_TIMEOUT)
        state["job_ids"][label] = job_id
        state["groups"][label] = {
            "job_id": job_id,
            "orders": orders,
            "state": None,
            "seconds": None,
            "gpu_usd": None,
        }
        running[label] = job_id
        state["peak_parallel_jobs"] = max(state["peak_parallel_jobs"], len(running))
        print(f"{label}: submitted {job_id} · {len(running)} running")

    def record_terminal(label: str, state_: str) -> None:
        job = job_info(state["job_ids"][label])
        created = datetime.fromisoformat(job["metadata"]["created_at"])
        finished_ = finished_time_safe(batch, label, job)
        seconds = (finished_ - created).total_seconds()
        state["groups"][label].update(
            state=state_,
            seconds=seconds,
            gpu_usd=round(seconds / 3600 * rate, 4),
        )
        finished[label] = seconds
        running.pop(label, None)
        print(f"{label}: {state_} · {seconds / 60:.1f} min · {state['groups'][label]['gpu_usd']} USD")

    def do_interrupt() -> None:
        """Cancel g1 with its checkpoint complete, fingerprint it, queue the replacement."""
        print(f"g1: {INTERRUPT_AFTER} pictures in the bucket — cancelling (the interruption)")
        cancel_and_wait(state["job_ids"]["g1"], "g1")
        record_terminal("g1", "CANCELLED")
        snapshot = fingerprints(batch, "g1")
        state["g1_fingerprints"] = snapshot  # sha256 + timestamps at interruption time
        state["completed_before_interruption"] = sorted(snapshot)
        state["resume_assigned"] = [
            order["id"] for order in assignments["g1"] if order["id"] not in snapshot
        ]
        # g1 "owns" only its complete pictures; the rest belong to the replacement.
        state["groups"]["g1"]["orders"] = [
            order for order in assignments["g1"] if order["id"] in snapshot
        ]
        state["groups"]["g1-resume"] = {
            "job_id": None,
            "orders": [order for order in assignments["g1"] if order["id"] not in snapshot],
            "state": None,
            "seconds": None,
            "gpu_usd": None,
        }
        state["interrupted"] = True
        pending.insert(0, "g1-resume")
        print(
            f"checkpoint: {len(snapshot)} saved ({state['completed_before_interruption']})"
            f" · {len(state['resume_assigned'])} to resume"
        )

    def over_limits() -> str:
        """A limit stops the run by refusing to submit any NEW Job (running ones finish)."""
        spent = 0.0
        for label, group in state["groups"].items():
            if group["seconds"] is not None:
                spent += group["seconds"]
            elif label in running:
                job = job_info(state["job_ids"][label])
                created = datetime.fromisoformat(job["metadata"]["created_at"])
                spent += (datetime.now(UTC) - created).total_seconds()
        if spent / 3600 * rate >= state["limits"]["budget_usd"]:
            return "budget_limit"
        if state["first_submit"]:
            minutes = (
                datetime.now(UTC) - datetime.fromisoformat(state["first_submit"])
            ).total_seconds() / 60
            if minutes >= state["limits"]["deadline_min"]:
                return "deadline_exceeded"
        return ""

    running: dict[str, str] = {}  # label -> job_id, not yet terminal
    finished: dict[str, float] = {}  # label -> billed seconds
    if pilot:
        pending = ["pilot"]
    else:
        pending = [f"g{i}" for i in range(1, 9)]

    while True:
        # A. record terminals
        for label in list(running):
            state_ = job_info(state["job_ids"][label])["status"]["state"]
            if state_ in TERMINAL:
                record_terminal(label, state_)

        # B. the scripted interruption
        if not pilot and not state["interrupted"] and state["job_ids"].get("g1"):
            if sum(1 for _ in picture_keys(batch, "g1")) >= INTERRUPT_AFTER:
                do_interrupt()

        # C. limits stop NEW submissions only
        if not state["outcome"]:
            state["outcome"] = over_limits()
            if state["outcome"]:
                print(f"limit hit: {state['outcome']} — no new Jobs will be submitted")

        # D. fill the two slots
        while len(running) < PARALLEL and pending and not state["outcome"]:
            label = pending.pop(0)
            if label in state["job_ids"]:
                # Already submitted on an earlier run: track it instead of skipping.
                existing = job_info(state["job_ids"][label])["status"]["state"]
                if existing in TERMINAL:
                    record_terminal(label, existing)
                else:
                    running[label] = state["job_ids"][label]
                continue
            submit(label)

        save_state(state_path, state)

        # E. done?
        if not running and (not pending or state["outcome"]):
            break
        time.sleep(10)

    state["last_outcome"] = now()
    gpu_usd = sum(group["gpu_usd"] or 0 for group in state["groups"].values())
    print(f"\nrun loop done · outcome: {state['outcome'] or 'completed'}")
    print(f"jobs: {len(state['job_ids'])} · peak parallel: {state['peak_parallel_jobs']} · GPU {gpu_usd:.4f} USD")
    if pilot:
        states = wait_for_jobs({"pilot": state["job_ids"]["pilot"]})
        state["groups"]["pilot"]["state"] = states["pilot"]
        count = sum(1 for _ in picture_keys(batch, "pilot"))
        print(f"pilot: {states['pilot']} · {count}/{PILOT_SIZE} illustrations in the bucket")
    save_state(state_path, state)
    (RUNS / ("pilot.log" if pilot else f"run_{run_id}.log")).write_text(tee.text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HW3 run driver (see module docstring)")
    parser.add_argument("--pilot", action="store_true", help="3 orders, no interrupt (~0.1 USD)")
    parser.add_argument("--run-id", default="hw3-run1", help="run name (2-37 lowercase/digits/hyphens)")
    args = parser.parse_args()
    if not os.environ.get("BUCKET"):
        print("Set BUCKET in hw3/.env first.")
        raise SystemExit(1)
    run(args.pilot, args.run_id)
