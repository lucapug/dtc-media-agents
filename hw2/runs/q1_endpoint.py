"""HW2 Q1 — tool calls with an Endpoint.

Section 1 of 03-gpu-tools with the homework idea (Leo, 9, red bicycle), run live.
The cells are the marimo port's section 1 verbatim; the only modification is the
IDEA the homework replaces Emma's with. `finally: stop_endpoints()` stays around
the run, as the homework asks.

    .venv/bin/python hw2/runs/q1_endpoint.py
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from typing import Literal

from run_common import RUNS, Tee

tee = Tee()
sys.stdout = tee

import nebius_serverless as ns  # noqa: E402
from gpu_utils import add_cost, costs, print_costs  # noqa: E402
from gen import ImageGenerator  # noqa: E402
from agent_utils import NamedCallback, lesson_model  # noqa: E402
from pydantic_ai import Agent, ModelRetry  # noqa: E402

SANA_MODEL = "Efficient-Large-Model/Sana_1600M_1024px_diffusers"
SANA_ENDPOINT_PRICE = 2.07  # the H100 spot price the homework fixes for Q3

# the homework's idea, verbatim (replaces Emma's)
IDEA = (
    "Leo's birthday card. Leo, 9, wished for a red bicycle. Show the bicycle with a big bow "
    "on its handlebars, on a green lawn on a sunny morning, with balloons tied to a fence "
    "behind it, in a whimsical children's-book style. "
    "No people, no faces, no text, no logos."
)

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


media_instructions = """
You make the keyframe for an animated Christmas card, based on the idea the user gives you.

You run the image model on a GPU endpoint. It costs money while it runs.
Start the sana endpoint, generate the image and stop the endpoint
as soon as you have it.

Answer with the path of the keyframe.
""".strip()

media_agent = Agent(
    name="media_agent",
    model=lesson_model(),
    tools=[
        start_endpoint,
        stop_endpoint,
        generate_image,
    ],
    instructions=media_instructions,
)


async def main():
    try:
        result = await media_agent.run(IDEA, event_stream_handler=NamedCallback(media_agent))
    finally:
        stop_endpoints()  # whatever happens to the agent, our code stops its Endpoints
    print("Keyframe path:", result.output)


asyncio.run(main())
print_costs()

calls = tee.tool_calls()
summary = {
    "question": "Q1 — how many tool calls did the agent make",
    "answer": len(calls),
    "tool_calls": calls,
    "keyframe": [p for p, _ in images],
    "costs": [{"item": c["item"], "seconds": c["seconds"], "usd": c["usd"]} for c in costs],
}
(RUNS / "q1_summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
