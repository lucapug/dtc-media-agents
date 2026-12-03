import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="02 · Media Agent (2.1 + 2.2)")


@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # 02 · Media Agent — lessons 2.1 + 2.2 (marimo edition)

        Rebuilds the notebook Alexey builds live in the videos (the one lesson notebook that
        is **not** committed to the course repo):

        1. **2.1** — direct generation: Sana makes an image, Wan2.2-I2V turns it into a video
           (the image becomes the first frame).
        2. **2.2** — a PydanticAI agent (`zai-org/GLM-5.3-Flash` on Nebius Token Factory) with
           the two generators as tools; `NamedCallback` prints every tool call; then
           `view_image` (`ToolReturn` + `BinaryContent`) lets the agent actually look at the
           image before making the video.

        ## Live checklist (only when the switch below is ON)

        - Sana Endpoint RUNNING — reuse your Module 1 endpoint; its bearer token goes in
          `IMAGE_TOKEN` in the `.env` next to this file.
        - Wan2.2-I2V-A14B Endpoint RUNNING — `VIDEO_ENDPOINT` and `VIDEO_TOKEN` in `.env`.
        - `NEBIUS_API_KEY` (Token Factory) in `.env`.
        - **After the run, stop both Endpoints** — they bill while RUNNING
          (`nebius ai endpoint list` to verify). Lesson 2.3's reference run: a Sana
          start-to-stop for one image cost about USD 0.15; video is the expensive step.

        Offline (switch OFF) every generation cell stops with a note — zero cost, safe for
        `marimo export html`.

        Companion notes: [notes/pydantic-ai-mini-course.md](../../notes/pydantic-ai-mini-course.md)
        """
    )
    return (mo,)


@app.cell
def _():
    import os
    import sys
    from pathlib import Path

    import dotenv

    NB_DIR = Path(__file__).parent
    sys.path.insert(0, str(NB_DIR))
    dotenv.load_dotenv(NB_DIR / ".env")
    return NB_DIR, os


@app.cell
def _(NB_DIR):
    assert (NB_DIR / "gen.py").exists(), "gen.py not found next to this notebook"
    assert (NB_DIR / "agent_utils.py").exists(), (
        "agent_utils.py not found next to this notebook"
    )


@app.cell
def _(mo, os):
    checks = [
        ("IMAGE_ENDPOINT", "Sana Endpoint URL"),
        ("IMAGE_TOKEN", "Sana bearer token (your Module 1 endpoint has one)"),
        ("VIDEO_ENDPOINT", "Wan2.2-I2V Endpoint URL"),
        ("VIDEO_TOKEN", "Wan2.2 bearer token"),
        ("NEBIUS_API_KEY", "Nebius Token Factory (agent model)"),
    ]
    rows = "\n".join(
        f"| `{name}` | {what} | {'set' if os.getenv(name) else 'MISSING'} |"
        for name, what in checks
    )
    mo.md(
        f"""
        ## Environment

        | Variable | What it is | Status |
        |---|---|---|
        {rows}

        `.env` is loaded from the folder of this notebook (never committed — `**.env` is in
        `.gitignore`). `BUCKET` and `S3_ENDPOINT_URL` from `.env.example` (this folder) are
        only needed in lesson 2.3.
        """
    )


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — calls the Endpoints and Token Factory (costs money)",
    )
    run_live
    return (run_live,)


@app.cell
def _(mo, run_live):
    def require_live(what: str):
        mo.stop(
            not run_live.value,
            mo.md(
                f"⏸️ {what}: skipped. Flip the switch above to run live — check the "
                "Endpoints are RUNNING first, and stop them right after the run."
            ),
        )

    return (require_live,)


@app.cell
def _(os, require_live):
    from gen import ImageGenerator

    require_live("Sana image generation (2.1)")
    sana_generator = ImageGenerator(
        os.environ["IMAGE_ENDPOINT"],
        "Efficient-Large-Model/Sana_1600M_1024px_diffusers",
        token=os.getenv("IMAGE_TOKEN"),
    )
    IDEA = "a desk lamp, a person working from home, dusk"
    seed_image = sana_generator.generate_image_tool(IDEA)
    seed_image
    return IDEA, sana_generator, seed_image


@app.cell
def _(mo, seed_image):
    mo.image(src=seed_image, width=420)


@app.cell
def _(os, require_live, seed_image):
    from gen import VideoGenerator

    require_live("Wan2.2 I2V video generation (2.1) — a few minutes on GPU")
    wan_generator = VideoGenerator(
        os.environ["VIDEO_ENDPOINT"],
        "Wan-AI/Wan2.2-I2V-A14B-Diffusers",
        token=os.environ["VIDEO_TOKEN"],
    )
    video_path = wan_generator.generate_video_tool("advertisement", seed_image, 5.0, 16)
    video_path
    return video_path, wan_generator


@app.cell
def _(mo, video_path):
    mo.video(src=video_path)


@app.cell
def _(mo):
    mo.md("""
    ## Why the video looks like the image, even though the agent only passed a path

    Two different channels:

    | Channel | What travels | Who sees it |
    |---|---|---|
    | agent → tool | a **path** (a string) | only the LLM |
    | tool → Endpoint | the **image bytes** | Wan2.2 |

    `generate_video` (`gen.py`) reads the file from disk —
    `image_bytes = Path(image_path).read_bytes()` — and posts it as multipart
    `input_reference` to the Wan2.2 endpoint. Wan2.2 is an **I2V** model: the image
    literally becomes the first frame, and even the video's width/height are computed
    from the image's aspect ratio (`video_size()` in `gen.py`). So the video derives
    from the seed image **by construction of the pipeline**, not because the prompt
    describes it — the video prompt only describes motion.

    The lesson's blind spot is the other channel: the *agent* only saw the path, so it
    could not tell what the image actually showed. `view_image` (below) fixes exactly
    that.
    """)


@app.cell
def _(require_live, sana_generator, wan_generator):
    from pydantic_ai import Agent
    from agent_utils import NamedCallback, token_factory_model

    require_live("Token Factory model + media agent v1 (tokens cost money)")
    model = token_factory_model("zai-org/GLM-5.3-Flash")

    media_instructions = """
    You help user create a video advertisement based on the idea they give you.

    First generate an image and then use the image to generate a video. The
    video should be 5 seconds with 16 fps unless user asks for a different
    configuration.
    """.strip()

    media_agent = Agent(
        model=model,
        tools=[
            sana_generator.generate_image_tool,
            wan_generator.generate_video_tool,
        ],
        instructions=media_instructions,
    )
    callback = NamedCallback(media_agent)
    media_agent
    return Agent, NamedCallback, callback, media_agent, model


@app.cell
async def _(IDEA, callback, media_agent, mo, require_live):
    require_live("Agent run v1 — 1 Sana generation + 1 Wan video + LLM tokens")
    result_v1 = await media_agent.run(IDEA, event_stream_handler=callback)
    mo.md(f"""## Agent v1 answer\n```\n{result_v1.output}\n```""")


@app.cell
def _(mo):
    mo.md("""
    ## Reading the v1 trace

    In the `TOOL CALL` lines above, notice:

    - The agent did **not** pass our one-line idea as-is: it wrote a much richer prompt
      for Sana and a separate *motion* prompt for Wan2.2 — this is what the agent is
      for ("so it can prompt them better").
    - `duration=5, fps=16` came from the **instructions**, not from the user message.
    - The image **path** returned by `generate_image_tool` flows straight into
      `generate_video_tool` — and the agent has no idea what the image shows.
    """)


@app.cell
def _(Agent, NamedCallback, model, sana_generator, wan_generator):
    from pydantic_ai import BinaryContent, ToolReturn

    def view_image(path: str) -> ToolReturn:
        """
        Look at an image. Use it to check a generated image before making a video from it.
        """
        with open(path, "rb") as fh:
            data = fh.read()
        return ToolReturn(
            return_value=f"Image {path} is attached",
            content=[BinaryContent(data=data, media_type="image/png")],
        )

    media_instructions_v2 = """
    You help user create a video advertisement based on the idea they give you.

    First generate an image and then use the image to generate a video. The
    video should be 5 seconds with 16 fps unless user asks for a different
    configuration.

    Before generating the video, make sure that the image contains what you expect.
    If it doesn't, regenerate it with a different prompt.
    """.strip()

    media_agent_v2 = Agent(
        model=model,
        tools=[
            sana_generator.generate_image_tool,
            wan_generator.generate_video_tool,
            view_image,
        ],
        instructions=media_instructions_v2,
    )
    # NamedCallback only needs the agent's name, and this one is different — rebuild it.
    callback_v2 = NamedCallback(media_agent_v2)
    media_agent_v2
    return callback_v2, media_agent_v2


@app.cell
async def _(IDEA, callback_v2, media_agent_v2, mo, require_live):
    require_live("Agent run v2 — adds one LLM image-read per check")
    result_v2 = await media_agent_v2.run(IDEA, event_stream_handler=callback_v2)
    mo.md(f"""## Agent v2 answer\n```\n{result_v2.output}\n```""")


@app.cell
def _(mo):
    mo.md("""
    ## Takeaways

    - In the v2 trace the order is `generate_image_tool` → `view_image` →
      `generate_video_tool`: the agent looks before it spends. If something is missing,
      the instructions tell it to regenerate first.
    - The "judge" here is the agent's own model reading an image — the separate, pinned
      judge with a typed verdict arrives in lesson 2.4.
    - Rules that cost money live in tool **code**, not in the prompt — that principle
      starts in 2.3 (`03-gpu-tools.ipynb`) and becomes the gate in 2.4.
    - After live runs: stop the Endpoints (`nebius ai endpoint list` — nothing RUNNING).

    Next steps: notebook `03-gpu-tools.ipynb` (2.3), then `04-judge-loop.ipynb`
    (2.4). Framework primer: `../notes/pydantic-ai-mini-course.md`. HW2 rebuilds this flow
    for recipe 041 (*torta della nonna*) on offline fakes.
    """)


if __name__ == "__main__":
    app.run()
