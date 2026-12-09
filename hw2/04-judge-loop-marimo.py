import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="2.4 · Judge Loop (marimo)")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # 2.4 · Review Images Before Making a Video — marimo edition

    Marimo port of `04-judge-loop.ipynb` (suffix `-marimo`). You build an image judge,
    test it on three images with known verdicts, and put it between the media agent and
    the video tool. The brief is Emma's Christmas card: a telescope on snow under a
    starry sky, no people and no text.

    Differences from the official `.ipynb`:

    - A `run_live` switch guards every cell that calls Token Factory (the judge tests
      in section 2 and the loop in section 4). Offline the notebook is **cost-free**
      and safe for `marimo export html` — the gate test of section 3 runs anyway.
    - `show_gallery` / `IPython.display.Video` are replaced by marimo-native
      `mo.image` / `mo.video`.
    - The judge-fixtures folder is found under the module's `assets/` — no downloads.

    You're done when:

    - section 2: the table shows three models' verdicts on three images, and you've
      pinned one model;
    - section 3: the gate test refuses an unreviewed keyframe, a rejected one and a
      second video;
    - section 4: the tool calls show options → `review_image` → a second batch →
      `generate_video` with the keyframe that passed.
    """)


@app.cell
def _(mo):
    mo.md("""
    > 💸 **Cost.** No GPU: the generation tools replay prepared images and a recorded
    > clip. The judge and the agent make real Token Factory calls, so you pay for LLM
    > tokens only. Section 2 makes 9 judge calls (3 images × 3 models) and section 4
    > about 10 more. Running a cell again repeats its calls — that is why those cells
    > sit behind the `run_live` switch below.
    """)


@app.cell
def _(mo):
    mo.md("""
    ## 0. Setup
    """)


@app.cell
def _():
    import asyncio
    import sys
    from pathlib import Path

    import dotenv

    NB_DIR = Path(__file__).parent
    CODE = NB_DIR if (NB_DIR / "agent_utils.py").is_file() else NB_DIR / "code"
    sys.path.insert(0, str(CODE))
    dotenv.load_dotenv(CODE / ".env", override=True)

    # Module 1's images and clips: next to this notebook (the guide's Setup), or in the
    # course repo
    FIXTURES = next(
        (
            p
            for p in (
                CODE / "judge-fixtures",
                CODE.parent / "assets" / "judge-fixtures",
            )
            if p.is_dir()
        ),
        None,
    )
    assert FIXTURES, "Put the judge-fixtures folder next to this notebook (the guide's Setup)"
    return FIXTURES, Path, asyncio


@app.cell
def _(mo):
    mo.md("""
    ### Live switch

    Offline, every Token Factory cell stops with a note and the gate test of section 3
    still runs. The media agent uses the model from 2.2 with its two fallbacks; the
    judge gets one model with no fallback — **pin it and test it** (section 2).
    """)


@app.cell
def _(mo):
    run_live = mo.ui.switch(
        value=False,
        label="Live mode — makes real Token Factory calls (pennies, but real)",
    )
    run_live
    return (run_live,)


@app.cell
def _(mo, run_live):
    def require_live(what: str):
        mo.stop(
            not run_live.value,
            mo.md(f"⏸️ {what}: skipped. Arm `run_live` above, then run this cell again."),
        )

    return (require_live,)


@app.cell
def _(require_live):
    from pydantic_ai import Agent

    from agent_utils import (
        FALLBACK_NAMES,
        MODEL_NAME,
        NamedCallback,
        lesson_model,
        token_factory_model,
    )

    require_live("Token Factory model with fallbacks (needs NEBIUS_API_KEY)")
    model = lesson_model()
    return (
        Agent,
        FALLBACK_NAMES,
        MODEL_NAME,
        NamedCallback,
        model,
        token_factory_model,
    )


@app.cell
def _(mo):
    def gallery(items, width=240):
        """Show (path, caption) items side by side: marimo-native replacement for
        agent_utils.show_gallery, which is IPython-only."""
        if not items:
            return mo.md("(no images)")
        return mo.hstack(
            [
                mo.vstack([mo.image(src=path, width=width), mo.plain_text(caption)])
                for path, caption in items
            ],
            wrap=True,
        )

    return (gallery,)


@app.cell
def _(mo):
    mo.md("""
    ## 1. The image judge

    In 2.2 the agent graded its own images and accepted one without the person the idea
    asked for. A separate judge has its own instructions and one job: compare an image
    with the brief. Its verdict decides whether a video Job starts, so section 2 tests
    it first. The brief says what the card must show and what it must not:
    """)


@app.cell
def _():
    brief = """
    Idea: Emma's Christmas card. Emma, 7, wished for a telescope: the telescope on snow under
    a starry night sky, with a small decorated Christmas tree and wrapped presents,
    in a whimsical children's-book style

    Must show: the telescope, snow on the ground, the night sky with stars
    Must not show: people or faces, readable text or letters, logos or brand names
    """.strip()
    return (brief,)


@app.cell
def _(mo):
    mo.md("""
    ### Return a decision the application can use

    The judge returns a `Review`, not free text:

    - `verdict`: `PASS` lets the image go on to the video, `RETRY` sends it back;
    - `problems`: what breaks the brief;
    - `fix`: how to change the image prompt.

    A `RETRY` with no problem or fix gives the agent nothing to change, so the
    validator refuses it and PydanticAI asks the judge again. A valid `Review` can
    still be wrong: section 2 checks that.
    """)


@app.cell
def _():
    from typing import Literal

    from pydantic import BaseModel, model_validator

    class Review(BaseModel):
        verdict: Literal["PASS", "RETRY"]
        problems: list[str]
        fix: str

        @model_validator(mode="after")
        def retry_says_what_to_change(self):
            if self.verdict == "RETRY" and not (self.problems and self.fix.strip()):
                raise ValueError(
                    "A RETRY needs at least one problem and a fix for the prompt."
                )
            return self

    return (Review,)


@app.cell
def _(mo):
    mo.md("""
    ### Create the image judge

    The brief goes into the judge's instructions, and `output_type=Review` sets the
    shape of its answer. We make the judge with a function of the model, so section 2
    can try the same judge on three models — **each one pinned, no fallback**: a
    fallback would switch judges on a busy minute, and you'd get verdicts from a model
    you didn't test.
    """)


@app.cell
def _(Agent, Review, brief):
    IMAGE_JUDGE = f"""
    You review keyframes for an animated Christmas card. Compare the image with the brief:

    {brief}

    PASS only if everything in "Must show" is clearly visible and nothing
    from "Must not show" is in the image. Otherwise RETRY: list the problems
    and say how to change the image prompt to fix them.
    """.strip()

    def image_judge_for(model) -> Agent:
        return Agent(
            model=model, name="image_judge", output_type=Review, instructions=IMAGE_JUDGE
        )

    return (image_judge_for,)


@app.cell
def _(mo):
    mo.md("""
    ### Send an image to the judge

    `judge()` sends one image with a review request. The result has the `Review` in
    `.output` and the tokens in `.usage`.
    """)


@app.cell
def _(Path):
    from pydantic_ai import BinaryContent

    def image_content(path: Path) -> BinaryContent:
        return BinaryContent(data=path.read_bytes(), media_type=f"image/{path.suffix[1:]}")

    async def judge(agent, image, **kwargs):
        """One judge call on one image. Returns the run: .output is the Review."""
        return await agent.run(["Review this image.", image_content(image)], **kwargs)

    return (judge,)


@app.cell
def _(mo):
    mo.md("""
    ## 2. Test the reviewer on three images

    We test the judge on images whose verdict we know, all from Module 1. A reference
    verdict is our label, and a label can be wrong too: when a model disagrees, look at
    the image before you decide who is right.
    """)


@app.cell
def _():
    CASES = {  # image -> its reference verdict
        "02-first-image.png": "PASS",  # 1.2: the telescope on snow under the stars
        "2b_gift_under_stars.webp": "RETRY",  # 1.1: everything the brief asks for, and Emma
        "h100_k01_illustration.png": "RETRY",  # 1.4: a signature in the bottom-right corner
    }
    return (CASES,)


@app.cell
def _(mo):
    mo.md("""
    ### Look at the images first

    Before the models do: find the telescope, the snow and the stars in each image, and
    what breaks the brief in the two rejected ones. Look at the corners too. An image
    can show everything the brief asks for and still fail on one small detail.
    """)


@app.cell
def _(CASES, FIXTURES, gallery):
    gallery([(FIXTURES / name, f"{name}: {verdict}") for name, verdict in CASES.items()])


@app.cell
def _(mo):
    mo.md("""
    ### Try one model

    **HW2 Q4**: run this cell with a shortened brief — remove "readable text or
    letters" and "logos or brand names" from the "Must not show" line, so it reads
    `Must not show: people or faces` — then count the PASS on the 3 images. **HW2
    Q5** restores the full line (what the `brief` cell above holds) and judges each
    image 5 times: 15 calls, count the verdicts that match the reference.
    """)


@app.cell
def _(CASES, FIXTURES, image_judge_for, judge, token_factory_model):
    async def try_judge(model_name: str, name: str) -> dict:
        """One model's review of one image: verdict, problems and fix, with its tokens,
        or the error."""
        agent = image_judge_for(token_factory_model(model_name))
        try:
            result = await judge(agent, FIXTURES / name)
        except Exception as exc:  # no image input, a timeout, an answer that isn't a Review
            return {
                "model": model_name,
                "case": name,
                "verdict": "error",
                "problems": [str(exc)[:100]],
                "fix": "",
                "tokens": 0,
            }
        return {
            "model": model_name,
            "case": name,
            "verdict": result.output.verdict,
            "problems": result.output.problems,
            "fix": result.output.fix,
            "tokens": result.usage.total_tokens,
        }

    def mark(t: dict) -> str:
        """The verdict, with ✓ if it matches the reference and ✗ if not."""
        return t["verdict"] + (" ✓" if t["verdict"] == CASES[t["case"]] else " ✗")

    return mark, try_judge


@app.cell
def _(CASES, FIXTURES, gallery, mark):
    def show_judge(model_trials: list[dict]):
        """One model's reviews: each image with its verdict against the reference."""
        rows = []
        for t in model_trials:
            lines = [f"{t['case']}: {mark(t)} (reference {CASES[t['case']]})", *t["problems"]]
            if t["fix"]:
                lines.append(f"fix: {t['fix']}")
            rows.append((FIXTURES / t["case"], "\n".join(lines)))
        return gallery(rows)

    return (show_judge,)


@app.cell
async def _(CASES, MODEL_NAME, asyncio, require_live, show_judge, try_judge):
    require_live("Judge test on one model — 3 Token Factory calls")
    one_model = await asyncio.gather(*[try_judge(MODEL_NAME, name) for name in CASES])
    show_judge(one_model)


@app.cell
def _(mo):
    mo.md("""
    ### Run the model comparison

    Three Token Factory models read images: the model from 2.2 and its two fallbacks.
    Each one judges every image once, with no fallback, so every verdict comes from the
    model in its column. A call that fails shows `error`, which isn't a `RETRY`.
    """)


@app.cell
async def _(
    CASES,
    FALLBACK_NAMES,
    MODEL_NAME,
    asyncio,
    require_live,
    try_judge,
):
    require_live("Model comparison — 9 Token Factory calls")
    JUDGE_MODELS = [MODEL_NAME, *FALLBACK_NAMES]

    trials = []
    for model_name in JUDGE_MODELS:
        trials += await asyncio.gather(*[try_judge(model_name, name) for name in CASES])
    return JUDGE_MODELS, trials


@app.cell
def _(mo):
    mo.md("""
    ### Read the results

    ✓: the verdict matches the reference. ✗: it doesn't, or the call failed. Two kinds
    of ✗ cost differently:

    - **false acceptance**: `PASS` on an image that breaks the brief. It lets the image
      into a video Job;
    - **false rejection**: `RETRY` on an image that meets the brief. It costs another
      keyframe batch.
    """)


@app.cell
def _(CASES, JUDGE_MODELS, mark, trials):
    by_key = {(t["model"], t["case"]): t for t in trials}  # (model, image) -> its trial

    print(
        f"{'image':<28}{'reference':<11}"
        + "".join(f"{m.split('/')[-1]:<24}" for m in JUDGE_MODELS)
    )
    for name, expected in CASES.items():
        print(
            f"{name:<28}{expected:<11}"
            + "".join(f"{mark(by_key[m, name]):<24}" for m in JUDGE_MODELS)
        )

    print()
    score = {}  # fewest false acceptances, then most right, then fewest tokens
    for m in JUDGE_MODELS:
        mine = [by_key[m, name] for name in CASES]
        right = sum(t["verdict"] == CASES[t["case"]] for t in mine)
        false_accepts = sum(
            t["verdict"] == "PASS" and CASES[t["case"]] == "RETRY" for t in mine
        )
        tokens = sum(t["tokens"] for t in mine)
        score[m] = (-false_accepts, right, -tokens)
        print(f"{m}: {right}/{len(mine)} right, false acceptances: {false_accepts}, tokens: {tokens}")
    return (score,)


@app.cell
def _(mo):
    mo.md("""
    ### Pin the judge model

    The next cell picks the model with the fewest false acceptances, then the most
    right, then the fewest tokens, and shows its review of each image. Check them, or
    set `JUDGE_MODEL` yourself and run the cell again:

    - did it see the person in `2b_gift_under_stars.webp`?
    - did it see the letters in the corner of `h100_k01_illustration.png`?
    - did it pass `02-first-image.png`?
    - would its fix change the prompt in the right direction?

    `show_judge(model)` shows the same for any model in `JUDGE_MODELS`.
    """)


@app.cell
def _(MODEL_NAME, image_judge_for, token_factory_model):
    # HW2 Q4/Q5: everyone uses the same judge — the model from 2.2, pinned, no fallback
    image_judge = image_judge_for(token_factory_model(MODEL_NAME))
    print("Judge model:", MODEL_NAME)
    return (image_judge,)


@app.cell
def _(mo):
    mo.md("""
    ## 3. No video without a PASS

    Now we give the media agent an image-review tool alongside its generation tools.
    Generation in this exercise uses prepared results: the first new keyframe request
    returns two images that the reference labels reject, the second returns one image
    that they accept, repeating the same prompts returns the same batch, and video
    generation returns a recorded clip.

    The prompt can't stop the agent from skipping the review, so the rules live in the
    tools:

    1. at most 2 new keyframe batches;
    2. one review per image: asking again returns the saved one;
    3. no video from a keyframe without a `PASS`;
    4. one video per card.

    The tools share a **Card** — the run's ledger, passed with `deps=` and read by each
    tool as `ctx.deps`. It stores the batches, the image reviews, and the video result.
    This state lives in memory: creating a new `Card()` or restarting the kernel resets
    it.
    """)


@app.cell
def _(Review):
    from dataclasses import dataclass, field

    # The replay: what a recorded run returned, in this order
    KEYFRAME_BATCHES = [
        ["2b_gift_under_stars.webp", "h100_k01_illustration.png"],  # a person; a signature
        ["02-first-image.png"],  # meets the brief
    ]
    CLIP = "h100_k01_clip.mp4"  # 1.4's clip

    @dataclass
    class Card:
        max_options: int = 4  # prompts per keyframe batch
        max_batches: int = 2  # new keyframe batches per card
        batches: dict[tuple, list[str]] = field(default_factory=dict)  # prompts -> images
        reviews: dict[str, Review] = field(default_factory=dict)  # image -> saved Review
        clips: list[str] | None = None  # the video, once generate_video made it

        def options(self) -> list[str]:
            return [name for batch in self.batches.values() for name in batch]

    return CLIP, Card, KEYFRAME_BATCHES


@app.cell
def _(mo):
    mo.md("""
    ### Replay a keyframe batch

    The generation tools replay prepared results instead of starting GPU Jobs. They
    take the same arguments as the Job tools of 2.3, so the agent and the rules don't
    change with real tools. New prompts get the next prepared batch; the same prompts
    again get the same batch and don't count. The replay ignores what the prompts say:
    the second batch isn't better because of the judge's fix, it's the next recording.
    """)


@app.cell
def _(Card, KEYFRAME_BATCHES):
    from pydantic_ai import ModelRetry, RunContext

    def generate_keyframe_options(ctx: RunContext[Card], prompts: list[str]) -> list[str] | str:
        """
        Generate one image per prompt as keyframe options for the card, and return their
        file names. Send different prompts for the same brief, then check each image with
        review_image.
        """
        card = ctx.deps
        if not 1 <= len(prompts) <= card.max_options:
            raise ModelRetry(f"Send between 1 and {card.max_options} prompts.")
        key = tuple(prompts)
        if key in card.batches:  # same prompts again: same images, and the batch counts once
            return card.batches[key]
        if len(card.batches) >= card.max_batches:
            return (
                "Stop: no keyframe batches left. Make the video from a keyframe that got "
                "PASS, or tell the user none did."
            )
        # A real tool starts a GPU Job here, as in 2.3. The replay returns the next batch
        card.batches[key] = KEYFRAME_BATCHES[len(card.batches) % len(KEYFRAME_BATCHES)]
        return card.batches[key]

    return ModelRetry, RunContext, generate_keyframe_options


@app.cell
def _(mo):
    mo.md("""
    ### The judge as a tool

    `review_image` takes only an image returned for this card. It asks the judge once
    and saves the `Review`; asking again returns the saved one, so the agent can't ask
    until it gets a `PASS`. A tool that calls another agent is **agent delegation**,
    and `usage=ctx.usage` counts the judge's tokens in the media agent's run.
    """)


@app.cell
def _(Card, FIXTURES, ModelRetry, Review, RunContext, image_judge, judge):
    async def review_image(ctx: RunContext[Card], image: str) -> Review:
        """
        Check a keyframe option against the brief before making a video from it.
        Pass one of the file names generate_keyframe_options returned.
        Returns PASS, or RETRY with the problems and a fix for the prompt.
        """
        card = ctx.deps
        if image not in card.options():
            raise ModelRetry("Pass one of the file names generate_keyframe_options returned.")
        if image not in card.reviews:  # one review per image: no second vote
            card.reviews[image] = (
                await judge(image_judge, FIXTURES / image, usage=ctx.usage)
            ).output
        return card.reviews[image]

    return (review_image,)


@app.cell
def _(mo):
    mo.md("""
    ### No PASS, no video: check it without the agent

    Before the video tool starts anything, `gate()` asks: did this keyframe come from
    this card, did the judge pass it, and is there no video yet? It returns why not, or
    `None`. It's plain code, so we can test it without the agent or any LLM call.
    """)


@app.function
def gate(card, keyframe: str) -> str | None:
    """Why this keyframe can't become the card's video, or None if it can."""
    if card.clips is not None:
        return "This card already has its video. Tell the user its name and stop."
    if keyframe not in card.options():
        return f"{keyframe} isn't one of this card's keyframe options."
    review = card.reviews.get(keyframe)
    if review is None:
        return f"{keyframe} hasn't been reviewed. Check it with review_image first."
    if review.verdict != "PASS":
        return (
            f"{keyframe} got RETRY: {'; '.join(review.problems)}. "
            f"Fix for the prompt: {review.fix}"
        )
    return None


@app.cell
def _(mo):
    mo.md("""
    The next cell uses a test card with made-up reviews. Predict each result before you
    run it: an unreviewed image, a `RETRY`, an image from another card, a `PASS`, and a
    second video. Only the `PASS`, before the first video, gets through. The asserts
    check it, with no LLM calls.
    """)


@app.cell
def _(CLIP, Card, FIXTURES, KEYFRAME_BATCHES, Review):
    # The gate on the replay's own fixtures, with the reference verdicts as reviews
    test = Card()
    first, second = KEYFRAME_BATCHES  # [2b_gift..., h100_k01...], [02-first-image]
    test.batches[("first prompts",)] = first
    assert all((FIXTURES / name).is_file() for name in test.options())

    test.reviews["2b_gift_under_stars.webp"] = Review(
        verdict="RETRY", problems=["Emma is in the frame"], fix="no people, only the telescope"
    )
    test.reviews["02-first-image.png"] = Review(
        verdict="PASS", problems=[], fix=""
    )  # reviewed, but not this card's

    cases = [  # the keyframe, and whether the gate should let it through
        ("unreviewed", "h100_k01_illustration.png", False),
        ("RETRY", "2b_gift_under_stars.webp", False),
        ("not an option", "02-first-image.png", False),  # a PASS, but not this card's batch
    ]
    for label, keyframe, allowed in cases:
        refusal = gate(test, keyframe)
        assert (refusal is None) == allowed, label
        print(f"{label:>14}: {refusal or 'allowed'}")

    test.batches[("second prompts",)] = second  # now the PASS image is this card's option
    assert gate(test, "02-first-image.png") is None
    print(f"{'PASS':>14}: allowed")

    test.clips = [CLIP]  # as if the video were made
    refusal = gate(test, "02-first-image.png")
    assert refusal, "a second video"
    print(f"{'a second video':>14}: {refusal}")


@app.cell
def _(mo):
    mo.md("""
    ### The video tool

    `generate_video` checks the gate first, and a refusal goes back to the agent as
    `ModelRetry`, with the reason. A real tool would then start a GPU Job: 10 to 20
    minutes, most of it loading the model. The replay returns 1.4's clip at once. That
    clip wasn't made from the keyframe that passed here: 1.4 made it from
    `h100_k01_illustration.png`.
    """)


@app.cell
def _(CLIP, Card, ModelRetry, RunContext):
    def generate_video(ctx: RunContext[Card], prompt: str, keyframe: str) -> str:
        """
        Make a 5-second clip from a keyframe that got PASS from review_image, and return
        the clip's name. The prompt says what moves in the clip.
        """
        card = ctx.deps
        refusal = gate(card, keyframe)
        if refusal:
            raise ModelRetry(refusal)
        # A real tool starts a GPU Job here. The replay returns the recorded clip
        card.clips = [CLIP]
        return CLIP

    return (generate_video,)


@app.cell
def _(mo):
    mo.md("""
    ## 4. Run the review-and-retry loop

    The media agent has three tools: ask for keyframe options, have the judge review
    one, and make a video from one that passed. The instructions describe the loop, and
    the tools enforce the limits. If no option passes before the limit, the agent says
    why there's no video.
    """)


@app.cell
def _(
    Agent,
    Card,
    generate_keyframe_options,
    generate_video,
    model,
    review_image,
):
    media_instructions = """
    You make an animated Christmas card from the brief the user gives you.

    1. Write 4 different prompts for the keyframe and generate them with one call
       to generate_keyframe_options.
    2. Check every option with review_image.
    3. If no option got PASS, call generate_keyframe_options once more, with prompts
       changed by the reviews' fix, and check the new options with review_image.
    4. If an option got PASS, call generate_video once, with that keyframe and a prompt
       that says what moves: a slow camera drift, softly falling snow, twinkling lights.
       No people, no faces, no text.
    5. Tell the user the clip's name and which keyframe passed. Nobody reviewed the clip
       itself, so don't say the clip is good.
    6. If no option got PASS, tell the user why there is no video.
    """.strip()

    media_agent = Agent(
        name="media_agent",
        model=model,
        deps_type=Card,
        tools=[generate_keyframe_options, review_image, generate_video],
        instructions=media_instructions,
    )
    media_agent
    return (media_agent,)


@app.cell
def _(mo):
    mo.md("""
    ### Predict the run, then start it

    With the replay, the expected path is: the first batch, two `RETRY`s, a second
    batch with new prompts, one `PASS`, one video. The judge makes real calls, so your
    run can differ: compare the printed tool calls with this path. The cell starts a
    new `Card()`.
    """)


@app.cell
async def _(Card, NamedCallback, brief, media_agent, mo, require_live):
    require_live("The review-and-retry loop — about 10 Token Factory calls")
    card = Card()  # 4 options per batch, 2 batches
    result = await media_agent.run(brief, deps=card, event_stream_handler=NamedCallback(media_agent))
    mo.md(f"""The agent's answer:\n```\n{result.output}\n```""")
    return (card,)


@app.cell
def _(mo):
    mo.md("""
    ### What the judge said

    Each keyframe option with its verdict, and the fix for a `RETRY`. With the tool
    calls above: which problems did the judge find, did the agent change its prompts
    before the second batch, and which keyframe let the video start?
    """)


@app.cell
def _(FIXTURES, card, gallery):
    def show_reviews(card):
        return gallery(
            [
                (
                    FIXTURES / name,
                    f"{name}: {review.verdict}"
                    + (f"\n{review.fix}" if review.verdict == "RETRY" else ""),
                )
                for name, review in card.reviews.items()
            ]
        )

    show_reviews(card)


@app.cell
def _(FIXTURES, card, mo):
    clips = card.clips or []
    mo.vstack([mo.video(src=FIXTURES / c) for c in clips]) if clips else mo.md(
        "(no clip made)"
    )


@app.cell
async def _(Card, NamedCallback, brief, media_agent, mo, require_live):
    require_live("HW2 Q6 — the review-and-retry loop with one batch (about 10 calls)")
    card_q6 = Card(max_batches=1)  # HW2 Q6: the card gets only one keyframe batch
    result_q6 = await media_agent.run(
        brief, deps=card_q6, event_stream_handler=NamedCallback(media_agent)
    )
    print(f"HW2 Q6: len(card.reviews) = {len(card_q6.reviews)}")
    for _name, _review in card_q6.reviews.items():
        print(f"  {_name}: {_review.verdict}")
    print(f"HW2 Q6: card.clips = {card_q6.clips}")
    mo.md(f"""HW2 Q6 — the agent's answer:\n```\n{result_q6.output}\n```""")


@app.cell
def _(mo):
    mo.md("""
    ### Watch the clip, then check yourself

    Watch the clip once. A keyframe that passed can still make a bad video: nothing
    moves, or a face appears halfway. Nobody judged this clip: evaluating videos is
    part of Module 4.

    You've got it if you can explain:

    - how the judge checks an image against the brief;
    - why an unreviewed or rejected keyframe can't reach the video tool;
    - why asking again returns the saved verdict;
    - how the judge's fix led the agent to a second batch.

    No Job ran, so there's nothing to clean up.
    """)


if __name__ == "__main__":
    app.run()
