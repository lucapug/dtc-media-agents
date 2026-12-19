"""Judge the saved HW3 illustrations against the per-order storybook brief.

    .venv/bin/python hw3/scripts/judge.py --run-id hw3-run2   # the full run
    .venv/bin/python hw3/scripts/judge.py --pilot             # the pilot group only

Creates the judge ONCE (lesson 2.4's Gemma 3 27B via Token Factory, JSON-schema
output, temperature 0) and reuses it across orders, exactly like the homework
shows. Each review passes the personalized `brief` (must-show / must-not-show
only — v2: the illustration prompt is NOT included, so the judge audits the
checklist, not the scene) to `review_picture`, replacing the Christmas checklist
of the lessons. Verdicts are cached by identity hash, so rerunning this script
costs nothing for pictures already reviewed.
"""

import argparse
import asyncio
import json
import os

from hw3_common import RUNS, SpotBatch
from pydantic_ai import Agent  # noqa: E402

from batch_costs import review_picture  # noqa: E402
from module2 import INSTRUCTIONS, LLMPrice, Review, judge_model  # noqa: E402

JUDGE_PRICE = LLMPrice(input_per_m=0.10, output_per_m=0.30)  # USD per million tokens


def build_judge() -> Agent:
    """The lesson's judge, with one HW3-specific fix to its construction.

    `module2.live_judge()` sends instructions AND the PromptedOutput schema as
    TWO consecutive system messages; Gemma 3 on Token Factory answers 400
    "Conversation roles must alternate" (probe: hw3/runs/judge_probe.py — v1
    fails, single-system variants work). So the schema is enforced server-side
    via `response_format` — the mechanism the lesson's own comment prescribes
    ("Gemma takes a JSON schema through response_format rather than a tool
    call") — and the checklist travels inside the user message.
    """
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": "review", "schema": Review.model_json_schema()},
    }
    return Agent(
        judge_model(),
        output_type=Review,
        model_settings={"temperature": 0, "extra_body": {"response_format": response_format}},
    )


def build_brief(order: dict) -> str:
    """The personalized checklist that REPLACES the lessons' Christmas brief.

    v2 lesson (run v1 tripped the floor at 5%): the brief must judge ONLY the
    checklist. Passing the whole illustration prompt as "Storybook scene: ..."
    made the judge audit scene props too (an invisible star-patterned blanket
    drew a RETRY). The lesson's review instructions (PASS/RETRY semantics,
    problems + fix) travel inside the user message, since the judge agent
    carries no system prompt.
    """
    return (
        f"{INSTRUCTIONS}\n\n"
        f"Must show: the gift, {order['wishlist']}, clearly present as the main "
        "subject of the image.\n"
        "Must not show: signatures, watermarks, letters, numbers, text, people, "
        "faces, logos."
    )


async def main(pilot: bool, run_id: str) -> None:
    state_path = RUNS / ("pilot_state.json" if pilot else f"run_state_{run_id}.json")
    state = json.loads(state_path.read_text())
    batch = SpotBatch(os.environ["BUCKET"], run_id=state["run_id"])
    judge = build_judge()  # one judge, reused across orders (homework requirement)

    reviews = {}
    for label, group in sorted(state["groups"].items()):
        for order in group["orders"]:
            review = await review_picture(
                batch, label, group["job_id"], order, judge, brief=build_brief(order)
            )
            reviews[order["id"]] = {
                "label": label,
                "verdict": review["verdict"],
                "tokens_in": review.get("tokens_in", 0),
                "tokens_out": review.get("tokens_out", 0),
                "image_sha256": review.get("image_sha256"),
                "reasons": review.get("reasons"),
                "fix": review.get("fix"),
            }
            print(f"{order['id']} ({label}): {review['verdict']}", flush=True)

    verdicts = [r["verdict"] for r in reviews.values()]
    accepted = verdicts.count("PASS")
    reviewed = sum(1 for v in verdicts if v not in ("MISSING", "INVALID"))
    tokens_in = sum(r["tokens_in"] for r in reviews.values())
    tokens_out = sum(r["tokens_out"] for r in reviews.values())
    judge_usd = JUDGE_PRICE.cost(tokens_in, tokens_out)
    floor = state["limits"]["min_acceptance"]
    rate = accepted / reviewed if reviewed else None
    report = {
        "run_id": state["run_id"],
        "judge_usd_per_million": JUDGE_PRICE.model_dump(),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "judge_usd": round(judge_usd, 4),
        "accepted": accepted,
        "reviewed": reviewed,
        "pass_rate": round(rate, 4) if rate is not None else None,
        "floor": floor,
        "below_floor": rate is not None and rate < floor,
        "reviews": reviews,
    }
    suffix = "_pilot" if pilot else f"_{run_id}"
    (RUNS / f"judge_results{suffix}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"\naccepted {accepted}/{reviewed} reviewed"
        + (f" · pass rate {rate:.0%} (floor {floor:.0%})" if rate is not None else "")
        + f" · judge cost {judge_usd:.4f} USD"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HW3 judge driver (see module docstring)")
    parser.add_argument("--pilot", action="store_true", help="judge the pilot group only")
    parser.add_argument("--run-id", default="hw3-run1", help="which run's state to judge")
    args = parser.parse_args()
    asyncio.run(main(args.pilot, args.run_id))
