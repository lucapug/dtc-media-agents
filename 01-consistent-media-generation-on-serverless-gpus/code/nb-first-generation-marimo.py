import marimo

__generated_with = "0.25.2"
app = marimo.App()


@app.cell
def _(mo):
    mo.md(r"""
    # First image through an Endpoint

    Run this notebook on your **laptop**. It calls Sana, an open text-to-image model, running on a GPU as a Nebius Serverless AI Endpoint.

    You'll generate an image, then run four small experiments that show what stays the same between generations and what doesn't. You're done when the images and your notes are on your laptop and the Endpoint is no longer `RUNNING`.

    > The Endpoint bills from the moment it starts until you stop it, idle or not. Create it right before you run this notebook, and finish with the last cell.

    Guide: [02-first-generation.md](../02-first-generation.md). Setup (account, credits, `uv`): the **Setup** section of the [module README](../README.md).

    > **marimo port of `nb-first-generation-local.ipynb`.** Same steps, same helper modules, same run folder and files. What changed to satisfy marimo: images render with `mo.image` instead of IPython's `display`; `prompt` is defined once (step 3) instead of restated, in its own cell apart from the demo POST; the Practice `scenes` dict is renamed `my_scenes`. And marimo is reactive: editing a cell marks the cells below it as *stale*, and running a stale cell that calls the Endpoint bills again — from step 6 on, the PNG cache makes repeats free, but steps 1–5 always re-bill. Run top to bottom like in Jupyter, and only run stale cells when you mean it.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    > ⚠️ **Read this first**
    >
    > 💸 **Prices here are examples only.** They come from our runs and price checks on the dates shown, and what you pay can differ: prices change, and spot prices can change every 15 minutes. For real prices, see [Compute pricing](https://docs.nebius.com/compute/resources/pricing) and [spot prices](https://docs.nebius.com/signup-billing/spot-pricing).
    >
    > ⚠️ **Remove all running resources after the lesson to prevent bills.** Stop or delete every Endpoint, Job and DevLab you started, even after a failed run, and delete bucket data you no longer need. An Endpoint or DevLab keeps billing while it runs, even when idle.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 1. Connect to your Endpoint

    Create the Endpoint in the web console first (see the guide). Then run this cell. It reads `code/.env` and the environment, and asks only for what is still missing: the HTTPS URL and the token.

    The answers are saved to `code/.env` (readable only by you, and ignored by Git). To be asked again, delete those lines and restart the kernel.

    The token is typed with `getpass`, so it is never echoed. Treat it like a password: don't paste it into a cell, a screenshot or a chat.

    > **marimo note:** the browser can't do hidden `getpass` input, so fill `BASE_URL=` and `TOKEN=` in `code/.env` **before** you start (copy `code/.env.example` and edit those two lines). `setup_endpoint()` then reads them and never asks.
    """)
    return


@app.cell
def _():
    import importlib
    import sys
    from pathlib import Path

    import marimo as mo

    MODULE = "01-consistent-media-generation-on-serverless-gpus"
    candidates = [Path.cwd(), Path.cwd() / "code", Path.cwd() / MODULE / "code"]
    found = [p for p in candidates if (p / "common.py").is_file()]
    assert found, "Open this notebook from the repository (its code/ folder)"
    CODE = found[0].resolve()
    sys.path.insert(0, str(CODE))

    import image
    import share_card as share_card_module

    # reload(image) keeps share_card already imported by that module.
    importlib.reload(share_card_module)
    importlib.reload(image)
    from common import asset_record, metrics, output_dir, setup_endpoint, wait_ready, write_json
    from image import ImageGenerator, cached_image, image_comparison, share_card

    BASE_URL, TOKEN = setup_endpoint()
    return (
        BASE_URL,
        ImageGenerator,
        TOKEN,
        asset_record,
        image,
        image_comparison,
        metrics,
        mo,
        output_dir,
        share_card,
        wait_ready,
        write_json,
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. Wait until it's ready

    `RUNNING` in the console means the container started, not that the model is loaded. Until the server has downloaded and loaded the weights, calls return `502`.

    This cell polls `/v1/models` every 2 seconds until the model answers. It gives up after 10 minutes; re-running it is safe.
    """)
    return


@app.cell
def _(BASE_URL, TOKEN, wait_ready):
    models = wait_ready(BASE_URL, TOKEN, deadline_s=600)
    print("Served models:", [m.get("id") for m in models["data"]])
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. Generate an image

    One POST to `/v1/images/generations`. The body is the model, the prompt, and the settings. The token goes in the `Authorization` header. The response is a PNG, base64-encoded in `data[0].b64_json`.

    Change the prompt if you like. Keep it free of real people, brands and known characters. Each side of `size` must be a multiple of 32.

    There is no seed in this request. The server picks one, so every run of the cell generates a new image.

    If `REQUESTS_CA_BUNDLE` is set, `requests` uses that file instead of the public CAs. This call passes the public bundle.
    """)
    return


@app.cell
def _():
    prompt = (
        "A storybook illustration of a brass telescope glowing on snow under a starry night sky, "
        "a small decorated tree and wrapped presents, warm colors, no people, no text"
    )

    request_data = {
        "model": "Efficient-Large-Model/Sana_1600M_1024px_diffusers",
        "prompt": prompt,
        "size": "512x512",
        "response_format": "b64_json",
    }
    return prompt, request_data


@app.cell
def _(BASE_URL, TOKEN, mo, request_data):
    import base64

    import certifi
    import requests

    response = requests.post(
        f"{BASE_URL}/v1/images/generations",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json=request_data,
        timeout=300,
        verify=certifi.where(),
    )
    response.raise_for_status()
    png = base64.b64decode(response.json()["data"][0]["b64_json"])
    mo.image(png)
    return


@app.cell
def _(mo):
    mo.md(r"""
    `ImageGenerator` posts the same kind of request, saves the PNG, and returns the path. Its default seed is 7, so the experiments below can repeat an image. Each call is one line.

    *(marimo: the prompt is the one from step 3 above — the Jupyter notebook restated it here, identical.)*
    """)
    return


@app.cell
def _(BASE_URL, ImageGenerator, TOKEN, mo, prompt):
    generator = ImageGenerator(BASE_URL, TOKEN)
    out = generator.generate_image(prompt)
    print("Saved", out)
    mo.image(str(out))
    return (generator,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 4. Same settings, same image

    Generate the same image three times with exactly the same settings. Then compare the hashes. With the same prompt, seed and settings on the same Endpoint, are the three images byte-identical?

    This cell also writes `metrics.json` to your run folder: the time of each of the three requests (`latency_s`, network included) and the settings. Set `ENDPOINT_GPU` to the GPU you picked in the Endpoint form: the notebook can't see it. It's a record of this run; lesson 05's homework measures a new run of ten assets the same way.
    """)
    return


@app.cell
def _(
    asset_record,
    generator,
    image_comparison,
    metrics,
    mo,
    output_dir,
    prompt,
    write_json,
):
    from models import SANA

    ENDPOINT_GPU = "L40S"  # the GPU in your Endpoint form; the notebook can't see it, so type it

    folder = output_dir(None)
    paths, latencies = [], []
    for index in range(3):
        paths.append(generator.generate_image(prompt, out=folder / f"asset-{index:03d}.png", seed=7))
        latencies.append(round(generator.last_s, 4))
    hashes = [asset_record(path)["sha256"] for path in paths]
    print("Hashes:", [h[:12] for h in hashes], "| identical:", len(set(hashes)) == 1)

    m = metrics(
        {"model": generator.model, "prompt": prompt, "seed": 7, "params": SANA.params},
        mode="endpoint",
    )
    m["env"]["gpu"] = ENDPOINT_GPU
    m["latency_s"] = latencies  # per request, measured on your laptop, network included
    m["assets"] = [asset_record(path) for path in paths]
    m["status"] = "completed"
    write_json(folder / "metrics.json", m)
    print(folder / "metrics.json")

    mo.image(image_comparison(paths))
    return (folder,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 5. Leave out the seed

    Same prompt and settings, but no seed: the server picks a random one for every call. Two calls, two different images. A seed you didn't record is a setting you can't repeat.
    """)
    return


@app.cell
def _(asset_record, folder, generator, image_comparison, mo, prompt):
    no_seed = []
    for i in (1, 2):
        path = generator.generate_image(prompt, out=folder / f"no-seed-{i}.png", seed=None)
        no_seed.append(asset_record(path))

    print("Identical:", no_seed[0]["sha256"] == no_seed[1]["sha256"])
    mo.image(image_comparison([folder / a["file"] for a in no_seed]))
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 6. The seed is a setting

    Now a character: the same description goes into every prompt below. First, the same scene with seed 7 and seed 8. The seed changes the picture as much as any other setting does.

    `cached_image` is the helper for every image after this. It hashes the model, prompt and seed into the file name. If that PNG is already in your run folder, it skips the Endpoint. Re-run the cell: you only wait when one of those three changed.

    Before you go on, look at the seed-7 image: does it show the scarf and the spectacles? If Sana skips a trait even here, don't count it in step 7.
    """)
    return


@app.cell
def _(folder, generator, image, image_comparison, mo):
    CHARACTER = (
        "a small red fox with a white chest, round brass spectacles and a green knitted scarf, "
        "holding a brass telescope; watercolor storybook illustration, soft painterly texture, no text"
    )
    scenes = {
        "snow": f"{CHARACTER}. The fox sits in the snow under a starry night sky.",
        "beach": f"{CHARACTER}. The fox sits on a sunny beach by the sea.",
    }


    def generate_image(prompt, seed=7, label="image", **settings):
        request = {"model": generator.model, "prompt": prompt, "seed": seed, **settings}
        path = folder / f"{label}-{image.request_id(**request)}.png"
        if not path.exists():
            generator.generate_image(prompt, out=path, seed=seed, **settings)
        return path


    def compare_images(paths):
        return mo.image(image_comparison(paths))


    compare_images(
        [
            generate_image(scenes["snow"], seed=7, label="snow-seed-7"),
            generate_image(scenes["snow"], seed=8, label="snow-seed-8"),
        ]
    )
    return compare_images, generate_image, scenes


@app.cell
def _(mo):
    mo.md(r"""
    ## 7. Same character, new scene

    Same character description, same seed, a different scene. Compare the two foxes: which traits survived, and which changed?

    A prompt describes a character. It does not hold one fixed. Keeping a character across scenes takes more than a prompt and a seed. You will try this yourself in *Practice*, then write what you saw in *Your notes*.
    """)
    return


@app.cell
def _(compare_images, generate_image, scenes):
    compare_images(
        [
            generate_image(scenes["snow"], seed=7, label="snow-seed-7"),
            generate_image(scenes["beach"], seed=7, label="beach-seed-7"),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## Inspiration

    Four more subjects. Each one repeats steps 6 and 7: two seeds in one scene, then the same seed in a new scene. Optional. Running a cell calls the Endpoint.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### Astronaut cat

    A character in a costume. Moon, then a sofa. Check whether the helmet and the backpack survive the move.
    """)
    return


@app.cell
def _(compare_images, generate_image):
    CAT = (
        "a round orange tabby cat with a white muzzle, wearing a teal spacesuit, "
        "a clear round helmet and a small red backpack; "
        "playful 3D animated film illustration, soft lighting, no text"
    )
    cat_scenes = {
        "moon": f"{CAT}. The cat sits on a moon rock, with Earth in the dark sky.",
        "sofa": f"{CAT}. The cat sits on a cozy living-room sofa beside a sleeping dog.",
    }


    # Different seeds, same scene.
    compare_images(
        [
            generate_image(cat_scenes["moon"], seed=7, label="astronaut-cat-moon-seed-7"),
            generate_image(cat_scenes["moon"], seed=8, label="astronaut-cat-moon-seed-8"),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### Catalog mug

    A product, not a character. Two seeds on white, then the same seed on white and pale blue. Check whether the handle and the lid stay the same mug.
    """)
    return


@app.cell
def _(compare_images, generate_image):
    PRODUCT = (
        "one matte cream-colored reusable coffee mug with a cylindrical body, "
        "a large orange C-shaped handle and a dark charcoal lid; "
        "photorealistic product photography, front three-quarter view, "
        "soft studio lighting, subtle contact shadow, no logo, no text"
    )
    product_scenes = {
        "white": f"{PRODUCT}. The mug stands on a seamless white studio background.",
        "blue": f"{PRODUCT}. The mug stands on a seamless pale-blue studio background.",
    }


    # Different seeds: does the model invent different versions of the product?
    compare_images(
        [
            generate_image(product_scenes["white"], seed=9, label="catalog-mug-white-seed-9"),
            generate_image(product_scenes["white"], seed=8, label="catalog-mug-white-seed-8"),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### Christmas card

    A holiday character and one gift. Workshop, then a doorstep. The prompt leaves the upper quarter empty, so a greeting could sit there.
    """)
    return


@app.cell
def _(compare_images, generate_image):
    CHRISTMAS_DRAGON = (
        "a small mint-green dragon with short purple horns, "
        "wearing a red knitted scarf, holding one golden gift box "
        "tied with a wide red ribbon; "
        "charming watercolor Christmas card illustration, "
        "soft paper texture, warm gentle colors, no text"
    )

    christmas_scenes = {
        "workshop": (
            f"{CHRISTMAS_DRAGON}. The dragon sits at a wooden wrapping table "
            "beside a small Christmas tree with warm fairy lights. "
            "Simple uncluttered composition, upper quarter mostly empty ivory paper."
        ),
        "doorstep": (
            f"{CHRISTMAS_DRAGON}. The dragon stands outside a cozy cottage door "
            "in gently falling snow, warm light spilling from the window. "
            "Simple uncluttered composition, upper quarter mostly empty ivory paper."
        ),
    }


    # Choose your favorite interpretation.
    compare_images(
        [
            generate_image(christmas_scenes["workshop"], seed=7, label="christmas-card-workshop-seed-7"),
            generate_image(christmas_scenes["workshop"], seed=8, label="christmas-card-workshop-seed-8"),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## Practice

    Your subject. Three steps, and each step changes one thing. Change the quoted lines, then run. The quotes start as a fox, so a run with no edits still produces images.

    Keep the text free of real people, brands and known characters. The Endpoint has to be `RUNNING`.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### 1. One character, one scene

    Look at the image before step 2. Count only the traits you can see. A trait the model skipped here was never held fixed.
    """)
    return


@app.cell
def _(compare_images, generate_image):
    # Change the quoted lines, then run.
    TITLE = "What I want to be when I grow up"  # e.g. Add you title here
    SUBJECT = "a small boy about five years old, with dark hair styled in a tall pompadour quiff, wearing denim overalls and yellow sneakers, cradling an oversized red electric guitar, much bigger than himself"
    STYLE = "warm watercolor storybook illustration, soft painterly texture, no text"
    # SCENE_A = ""

    # (marimo: renamed from `scenes`, which step 6 already defines)
    my_scenes = {
        "scene_1": f"{SUBJECT}. Practicing in a cozy bedroom at home, sitting on the rug beside a record player, warm evening light through the window.",
        "scene_2": f"{SUBJECT}. Standing in a recording studio, next to a big guitar amplifier, with a drum kit and microphones in the background.",
        "scene_3": f"{SUBJECT}. Performing on a small festival stage under warm spotlights, with a cheering crowd in front of the stage.",
    }

    SEED = 7


    my_images = [
        generate_image(f"{my_scenes[scene]} {STYLE}", SEED, label="mine", size="512x512")
        for scene in my_scenes
    ]
    compare_images(my_images)
    return TITLE, my_images


@app.cell
def _(mo):
    mo.md(r"""
    ## Your notes

    One line each — these are the four questions from the guide:

    1. Same character, new scene: which traits survived, and which changed?
    2. What must stay fixed to get the same image again?
    3. Why didn't the seed keep the character the same?
    4. What would you try for a product that needs the same character in every scene?
    """)
    return


@app.cell
def _():
    NOTES = """
    1. Traits that survived the scene change: the boy's dark hair styled in a tall pompadour quiff, denim overalls, yellow sneakers. As for the oversized guitar , it was not really oversized but indeed red in all the scenes..
    2. To get the same image again, what must stay fixed: prompt, seed, model, size, and any other parameters that affect the generation.
    3. Why the seed didn't hold the character: the seed only controls the random number generator, so if the prompt changes, the model may generate a different character even with the same seed.
    4. For a product needing one character everywhere, I would try: give a reference image of the character to the model to maintain consistency across scenes.
    """
    print(NOTES)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## A card to share

    `share_card` builds one picture from the three Practice images. A line break in the headline is a line break on the card. The file is saved in your run folder.
    """)
    return


@app.cell
def _(TITLE, folder, mo, my_images, share_card):
    # A line break in the string is a line break on the card.
    card = share_card(my_images, TITLE, out=folder / "share-card.png")
    mo.image(str(card))
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 8. Stop the Endpoint

    Do it now: open the Endpoint in the [web console](https://console.nebius.com/), click **Stop** (or **Delete**), and check that its status is `STOPPED`.

    - **Stop** keeps the Endpoint and its URL; start it again later. Nothing bills for compute while it's stopped.
    - **Delete** removes it. A new Endpoint gets a new URL and token. Delete `BASE_URL` and `TOKEN` from `code/.env`, restart the kernel, and run step 1 again.

    You're done when:

    - [ ] `runs/first-image.png` shows your image.
    - [ ] Your run folder has the images from steps 4 to 7 and from Practice.
    - [ ] You've answered the four questions in *Your notes*.
    - [ ] Your run folder has `metrics.json` and `share-card.png`, the picture you'd post.
    - [ ] The Endpoint is `STOPPED` or deleted.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    > ⚠️ **Remove all running resources after the lesson to prevent bills.** Stop or delete every Endpoint, Job and DevLab you started, even after a failed run, and delete bucket data you no longer need. An Endpoint or DevLab keeps billing while it runs, even when idle.
    """)
    return


if __name__ == "__main__":
    app.run()
