"""Scratch probe: why does live_judge() 400 on gemma-3-27b-it (role alternation)?

Variants, cheapest first, one real pilot PNG each:
  v1  live_judge() as the lesson builds it      -> expected 400 (reproduce)
  v2  same agent WITHOUT instructions           -> schema system + user only
  v3  no instructions, checklist inside brief   -> single system + user
"""

import asyncio
import io
import json
import os
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent
sys.path.insert(0, str(RUNS.parent / "scripts"))
for rel in (
    "01-consistent-media-generation-on-serverless-gpus/code",
    "02-multi-agent-media-workflows/code",
    "03-batch-media-generation-at-scale/code",
):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / rel))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(RUNS.parent / ".env", override=True)

from pydantic_ai import BinaryContent, PromptedOutput  # noqa: E402

from module2 import INSTRUCTIONS, Review, judge_model, live_judge  # noqa: E402


def png_bytes() -> bytes:
    """One real pilot illustration from the bucket."""
    from batch_jobs import SpotBatch, read_object

    state = json.loads((RUNS / "pilot_state.json").read_text())
    batch = SpotBatch(os.environ["BUCKET"], run_id=state["run_id"])
    return read_object(batch.s3, batch.bucket, f"{batch.prefix}/pilot/cards/k01/illustration.png")


BRIEF = (
    "Storybook scene: a telescope glowing softly in a cozy storybook scene.\n"
    "Must show: the gift, a telescope, as the hero object of the scene.\n"
    "Must not show: people, faces, lettering, logos."
)


async def try_variant(name: str, judge, message_parts) -> str:
    try:
        result = await judge.run(message_parts)
        verdict = getattr(result.output, "verdict", result.output)
        print(f"{name}: OK -> {verdict}")
        return "OK"
    except Exception as exc:
        msg = str(exc).splitlines()[-1][:110]
        print(f"{name}: FAIL -> {msg}")
        return "FAIL"


async def main() -> None:
    data = png_bytes()
    print(f"image: {len(data)} bytes")

    v1 = live_judge()
    await try_variant("v1 live_judge (instructions + PromptedOutput)", v1, [BRIEF, BinaryContent(data=data, media_type="image/png")])

    v2 = type(v1)(
        judge_model(),
        output_type=PromptedOutput(Review),
        model_settings={"temperature": 0, "extra_body": {
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "review", "schema": Review.model_json_schema()},
            }
        }},
    )
    await try_variant("v2 PromptedOutput, no instructions", v2, [INSTRUCTIONS + "\n\n" + BRIEF, BinaryContent(data=data, media_type="image/png")])

    from pydantic_ai import Agent

    v3 = Agent(
        judge_model(),
        output_type=Review,
        model_settings={"temperature": 0, "extra_body": {
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "review", "schema": Review.model_json_schema()},
            }
        }},
    )
    await try_variant("v3 plain output_type=Review (server schema)", v3, [INSTRUCTIONS + "\n\n" + BRIEF, BinaryContent(data=data, media_type="image/png")])


if __name__ == "__main__":
    asyncio.run(main())
