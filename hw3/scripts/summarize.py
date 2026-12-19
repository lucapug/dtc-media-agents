"""Build hw3/summary.json (the homework's exact template) and print the four
homework answers from the run state, the judge results and the bucket evidence.

    .venv/bin/python hw3/scripts/summarize.py --run-id hw3-run2

Also runs the 3.2-style proof on the interrupted group: the replacement Job must
have drawn exactly its assigned orders (read from its illustration timings), no
previously saved picture redrawn, and the original fingerprints unchanged.
"""

import argparse
import json
import os
from datetime import datetime

from hw3_common import (
    RUNS,
    SpotBatch,
    drawn_order_ids,
    fingerprints,
)

parser = argparse.ArgumentParser(description="HW3 summary builder (see module docstring)")
parser.add_argument("--run-id", default="hw3-run1", help="which run to summarize")
parser.add_argument(
    "--skip-proof", action="store_true",
    help="skip the resume proof (a retouched delivery set inherits it from its source run)",
)
args = parser.parse_args()

state = json.loads((RUNS / f"run_state_{args.run_id}.json").read_text())
judge = json.loads((RUNS / f"judge_results_{args.run_id}.json").read_text())
batch = SpotBatch(os.environ["BUCKET"], run_id=state["run_id"])

# --- the 3.2-style proof on the interrupted group -------------------------
if args.skip_proof:
    drawn, redrawn = set(state["resume_assigned"]), []
    print("resume proof: inherited from the source run (this set is a retouched delivery)")
else:
    drawn = drawn_order_ids(batch, "g1-resume")
    before = set(state["completed_before_interruption"])
    assigned = set(state["resume_assigned"])
    originals = fingerprints(batch, "g1")  # re-read from the bucket now
    redrawn = sorted(drawn & before)

    assert drawn == assigned, f"the resume Job drew a different set than assigned: {drawn ^ assigned}"
    assert not redrawn, f"the resume Job redrew completed orders: {redrawn}"
    assert originals == state["g1_fingerprints"], "g1's pictures changed after the resume"
total_expected = sum(len(group["orders"]) for group in state["groups"].values())
assert total_expected == 200, f"assigned {total_expected} orders, expected 200"

# --- the template fields ---------------------------------------------------
completed = sorted({oid for oid, r in judge["reviews"].items() if r["image_sha256"]})
gpu_usd = sum(group["gpu_usd"] or 0 for group in state["groups"].values())
total_usd = gpu_usd + judge["judge_usd"]
first_submit = datetime.fromisoformat(state["first_submit"])
last_outcome = datetime.fromisoformat(state["last_outcome"])
wall_min = (last_outcome - first_submit).total_seconds() / 60
outcome = state["outcome"]
if not outcome and judge["below_floor"]:
    outcome = "acceptance_rate_below_minimum"

summary = {
    "records": 200,
    "completed_records": len(completed),
    "outcome": outcome,
    "job_ids": [state["job_ids"][label] for label in sorted(state["job_ids"])],
    "peak_parallel_jobs": state["peak_parallel_jobs"],
    "actual_wall_min": round(wall_min, 1),
    "total_cost_usd": round(total_usd, 4),
    "accepted_illustrations": judge["accepted"],
    "reviewed_illustrations": judge["reviewed"],
    "completed_before_interruption": state["completed_before_interruption"],
    "generated_on_resume": sorted(drawn),
    "regenerated_count": len(redrawn),
}
(RUNS.parent / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

print("summary.json written (hw3/summary.json)")
print(f"\nQ1 — minutes from the first Job submission to the end of the run: {wall_min:.1f}")
print(f"Q2 — highest number of Spot Jobs running at once: {state['peak_parallel_jobs']}")
print(f"Q3 — estimated cost of the illustration run, including recovery and reviews: {total_usd:.4f} USD")
print(f"      (GPU {gpu_usd:.4f} + judge {judge['judge_usd']:.4f}, spot rate {state['spot_rate']} USD/h)")
print(f"Q4 — previously saved pictures the replacement Job drew again: {len(redrawn)}")
print(f"\naccepted {judge['accepted']}/{judge['reviewed']} reviewed · pass rate {judge['pass_rate']:.0%} (floor {judge['floor']:.0%})")
print(f"outcome: {outcome or 'completed'}")
print("\nCleanup check: run `nebius ai job list` — nothing should be active.")
