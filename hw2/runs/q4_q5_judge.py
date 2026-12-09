"""HW2 Q4 + Q5 — judging with a shorter brief, then judge consistency.

From 04-judge-loop, run live (Token Factory calls only, no GPU). Q4 removes
"readable text or letters" and "logos or brand names" from the "Must not show"
line, sets the judge to the model from 2.2 (MODEL_NAME) and judges the 3 test
images in CASES once each. Q5 restores the full line and judges each image
5 times, counting the verdicts that match the reference.

    .venv/bin/python hw2/runs/q4_q5_judge.py
"""

import asyncio
import json
import sys
from pathlib import Path

from run_common import RUNS, Tee, HW

tee = Tee()
sys.stdout = tee

from agent_utils import MODEL_NAME, token_factory_model  # noqa: E402
from pydantic_ai import Agent, BinaryContent  # noqa: E402
from pydantic import BaseModel, model_validator  # noqa: E402
from typing import Literal  # noqa: E402

FIXTURES = HW / "judge-fixtures"
assert FIXTURES.is_dir(), "judge-fixtures not found next to hw2/"

CASES = {  # image -> its reference verdict
    "02-first-image.png": "PASS",  # 1.2: the telescope on snow under the stars
    "2b_gift_under_stars.webp": "RETRY",  # 1.1: everything the brief asks for, and Emma
    "h100_k01_illustration.png": "RETRY",  # 1.4: a signature in the bottom-right corner
}

# The two "Must not show" lines: Q4's shortened one and Q5's restored full one
MUST_NOT_SHOW_Q4 = "Must not show: people or faces"
MUST_NOT_SHOW_Q5 = "Must not show: people or faces, readable text or letters, logos or brand names"

BRIEF_TEMPLATE = """
Idea: Emma's Christmas card. Emma, 7, wished for a telescope: the telescope on snow under
a starry night sky, with a small decorated Christmas tree and wrapped presents,
in a whimsical children's-book style

Must show: the telescope, snow on the ground, the night sky with stars
{must_not_show}
""".strip()


class Review(BaseModel):
    verdict: Literal["PASS", "RETRY"]
    problems: list[str]
    fix: str

    @model_validator(mode="after")
    def retry_says_what_to_change(self):
        if self.verdict == "RETRY" and not (self.problems and self.fix.strip()):
            raise ValueError("A RETRY needs at least one problem and a fix for the prompt.")
        return self


def image_judge_for(brief: str) -> Agent:
    """The judge of 04-judge-loop, built from a brief (so Q4 and Q5 differ only in
    the "Must not show" line), pinned to the model from 2.2, no fallback."""
    image_judge_instructions = f"""
    You review keyframes for an animated Christmas card. Compare the image with the brief:

    {brief}

    PASS only if everything in "Must show" is clearly visible and nothing
    from "Must not show" is in the image. Otherwise RETRY: list the problems
    and say how to change the image prompt to fix them.
    """.strip()
    return Agent(
        model=token_factory_model(MODEL_NAME),
        name="image_judge",
        output_type=Review,
        instructions=image_judge_instructions,
    )


def image_content(path: Path) -> BinaryContent:
    return BinaryContent(data=path.read_bytes(), media_type=f"image/{path.suffix[1:]}")


async def judge(agent: Agent, image: Path, **kwargs):
    """One judge call on one image. Returns the run: .output is the Review."""
    return await agent.run(["Review this image.", image_content(image)], **kwargs)


async def q4():
    """Shorter brief: one judge call per image — how many PASS?"""
    brief = BRIEF_TEMPLATE.format(must_not_show=MUST_NOT_SHOW_Q4)
    image_judge = image_judge_for(brief)
    verdicts = {}
    for name in CASES:
        result = await judge(image_judge, FIXTURES / name)
        verdicts[name] = {
            "verdict": result.output.verdict,
            "problems": result.output.problems,
            "fix": result.output.fix,
        }
        print(f"Q4 {name}: {result.output.verdict}  (reference {CASES[name]})")
        if result.output.problems:
            print(f"   problems: {result.output.problems}")
    passes = sum(v["verdict"] == "PASS" for v in verdicts.values())
    print(f"Q4: PASS on {passes} of {len(CASES)}")
    return verdicts, passes


async def q5():
    """Full brief: 5 judge calls per image, 15 in total — how many match?"""
    brief = BRIEF_TEMPLATE.format(must_not_show=MUST_NOT_SHOW_Q5)
    image_judge = image_judge_for(brief)
    trials = {}
    matches = 0
    for name, expected in CASES.items():
        trials[name] = []
        for _ in range(5):
            result = await judge(image_judge, FIXTURES / name)
            matches += result.output.verdict == expected
            trials[name].append(result.output.verdict)
        print(f"Q5 {name}: {trials[name]} (reference {expected})")
    print(f"Q5: {matches} of 15 verdicts match the reference")
    return trials, matches


async def main():
    q4_verdicts, q4_passes = await q4()
    print()
    q5_trials, q5_matches = await q5()
    summary = {
        "question": "Q4 — PASS with the shorter brief / Q5 — matches with the full brief",
        "judge_model": MODEL_NAME,
        "answer_q4": q4_passes,
        "q4_verdicts": q4_verdicts,
        "answer_q5": q5_matches,
        "q5_trials": q5_trials,
    }
    (RUNS / "q4_q5_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


asyncio.run(main())
