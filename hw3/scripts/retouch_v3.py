"""HW3 v3 — the repair route: retouch the Sana corner signatures, re-judge.

    .venv/bin/python hw3/scripts/retouch_v3.py

Run v2 ended at 1% PASS: 188/190 RETRYs cite a model-baked corner signature
(prompt negatives cannot remove it — v1→v2 proved that). This script applies
the repair-triage route: for every RETRY illustration, feather-blur the two
bottom corners (where Sana drops its artist mark) and upload the result under
the `hw3-run3` prefix; the 2 PASS originals are copied verbatim, so `hw3-run3`
becomes the final 200-image delivery set at zero GPU cost. Deterministic
(PIL, fixed parameters). Provenance is recorded in run_state_hw3-run3.json.

Then: judge.py --run-id hw3-run3 · summarize.py --run-id hw3-run3 --skip-proof
(the interrupt/resume proof is run2's, already produced by its own summarize).
"""

import io
import json
import os
from datetime import datetime, timezone

from botocore.exceptions import ClientError
from PIL import Image, ImageDraw, ImageFilter

from hw3_common import RUNS, SpotBatch, read_object

SOURCE_RUN = "hw3-run2"
V3_RUN = "hw3-run3"
PREFIX = "runs/03-batch-media-generation-at-scale"
SOURCE_PREFIX = f"{PREFIX}/{SOURCE_RUN}"
V3_PREFIX = f"{PREFIX}/{V3_RUN}"
CORNER = 132   # px square treated at each bottom corner
BLUR = 18      # Gaussian radius inside the corner
FEATHER = 12   # mask feather so the patch blends into the picture
source = target = None  # SpotBatch sessions, set in main()


def retouch(img: Image.Image) -> Image.Image:
    """Feather-blur the two bottom corners; deterministic, parameter-fixed."""
    width, height = img.size
    blurred = img.filter(ImageFilter.GaussianBlur(BLUR))
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rectangle((width - CORNER, height - CORNER, width, height), fill=255)
    draw.rectangle((0, height - CORNER, CORNER, height), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(FEATHER))
    return Image.composite(blurred, img, mask)


def process_one(task: tuple) -> str:
    """Download one illustration, retouch (or copy), upload to the v3 prefix."""
    label, order, verdict = task
    oid = order["id"]
    source_key = f"{SOURCE_PREFIX}/{label}/cards/{oid}/illustration.png"
    target_key = f"{V3_PREFIX}/{label}/cards/{oid}/illustration.png"
    try:
        target.s3.head_object(Bucket=target.bucket, Key=target_key)
        return "already"  # a previous run uploaded it; deterministic overwrite adds nothing
    except ClientError:
        pass
    data = read_object(source.s3, source.bucket, source_key)
    if data is None:
        return "missing"
    if verdict == "PASS":
        payload = data
    else:
        with Image.open(io.BytesIO(data)) as img:
            buffer = io.BytesIO()
            retouch(img.convert("RGB")).save(buffer, format="PNG")
        payload = buffer.getvalue()
    target.s3.put_object(
        Bucket=target.bucket, Key=target_key, Body=payload, ContentType="image/png"
    )
    return "copied" if verdict == "PASS" else "retouched"


def main() -> None:
    state = json.loads((RUNS / f"run_state_{SOURCE_RUN}.json").read_text())
    results = json.loads((RUNS / f"judge_results_{SOURCE_RUN}.json").read_text())
    global source, target
    source = SpotBatch(os.environ["BUCKET"], run_id=SOURCE_RUN)
    target = SpotBatch(os.environ["BUCKET"], run_id=V3_RUN)

    tasks = [
        (label, order, results["reviews"].get(order["id"], {}).get("verdict"))
        for label, group in sorted(state["groups"].items())
        for order in group["orders"]
    ]
    from concurrent.futures import ThreadPoolExecutor

    outcomes = {"retouched": 0, "copied": 0, "already": 0, "missing": 0}
    touched_ids = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        for (label, order, _), outcome in zip(tasks, pool.map(process_one, tasks)):
            outcomes[outcome] += 1
            if outcome == "retouched":
                touched_ids.append(order["id"])
            if (sum(outcomes.values())) % 40 == 0:
                print(f"{sum(outcomes.values())}/{len(tasks)} objects done", flush=True)

    v3_state = dict(state)
    v3_state.update(
        run_id=V3_RUN,
        retouch={
            "method": "feather-blur bottom corners",
            "corner_px": CORNER,
            "blur_radius": BLUR,
            "feather_px": FEATHER,
            "source_run": SOURCE_RUN,
            "retouched": outcomes["retouched"],
            "copied_verbatim": outcomes["copied"],
            "already_uploaded": outcomes["already"],
            "applied_at": datetime.now(timezone.utc).isoformat(),
        },
        retouched_ids=sorted(touched_ids),
    )
    (RUNS / f"run_state_{V3_RUN}.json").write_text(json.dumps(v3_state, indent=2) + "\n")
    print(f"\nv3 set ready: {outcomes['retouched']} retouched + {outcomes['copied']} copied"
          f" ({outcomes['already']} already there) under {V3_RUN}")


if __name__ == "__main__":
    main()
