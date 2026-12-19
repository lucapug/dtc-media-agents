"""Build the Learning-in-Public images for the HW3 LinkedIn post.

    .venv/bin/python hw3/scripts/make_lip_images.py

Writes into hw3/runs/lip/ (committed as evidence):
- lip_contact_sheet_g2.png — the 25-illustration grid of one complete group
  (the "scale" shot; swap GROUP_LABEL below to feature a different group);
- lip_best_of.png — a 3x2 collage of featured illustrations (swap the ids in
  FEATURED to feature your favorites);
- lip_hero_k07.png — one full-resolution illustration;
- lip_signature_zoom.png — 4x zoom of the fake artist signature the judge
  caught in v1 (the plot-twist shot: this is what the acceptance floor stops).
"""

import io
import os
from pathlib import Path

from PIL import Image

from hw3_common import RUNS, HW, SpotBatch, read_object, read_rows
from batch_jobs import contact_sheet  # noqa: E402

import json

batch = SpotBatch(os.environ["BUCKET"], run_id="hw3-run2")
state = json.loads((RUNS / "run_state_hw3-run2.json").read_text())
orders = read_rows(HW / "orders.csv")
out = RUNS / "lip"
out.mkdir(exist_ok=True)

GROUP_LABEL = "g2"
FEATURED = ["k07", "k01", "k26", "k84", "k116", "k179"]  # swap with your favorites


def fetch(oid: str, label: str) -> Image.Image:
    key = f"{batch.prefix}/{label}/cards/{oid}/illustration.png"
    data = read_object(batch.s3, batch.bucket, key)
    with Image.open(io.BytesIO(data)) as img:
        return img.convert("RGB")


# 1. Contact sheet: one full group of 25 (the scale shot).
records = state["groups"][GROUP_LABEL]["orders"]
pictures = {o["id"]: fetch(o["id"], GROUP_LABEL) for o in records}
sheet = contact_sheet(records, pictures)
sheet.save(out / "lip_contact_sheet_g2.png")
print(f"contact sheet: {sheet.size}")

# 2. Best-of collage (3x2).
tile = 256
collage = Image.new("RGB", (tile * 3, tile * 2), "white")
id_to_label = {o["id"]: label for label, group in state["groups"].items() for o in group["orders"]}
for i, oid in enumerate(FEATURED):
    img = fetch(oid, id_to_label[oid]).resize((tile, tile))
    collage.paste(img, ((i % 3) * tile, (i // 3) * tile))
collage.save(out / "lip_best_of.png")
print(f"best-of collage: {collage.size} (featured: {FEATURED})")

# 3. Hero at full resolution.
hero = fetch(FEATURED[0], id_to_label[FEATURED[0]])
hero.save(out / f"lip_hero_{FEATURED[0]}.png")
print(f"hero: {hero.size}")

# 4. The plot twist: 4x zoom of the fake artist signature the judge caught (v1 k07).
v1_prefix = "runs/03-batch-media-generation-at-scale/hw3-run1"
v1 = SpotBatch(os.environ["BUCKET"], run_id="hw3-run1")
data = read_object(v1.s3, v1.bucket, f"{v1_prefix}/g1/cards/k07/illustration.png")
with Image.open(io.BytesIO(data)) as img:
    corner = img.convert("RGB").crop((372, 372, 512, 512)).resize((560, 560), Image.LANCZOS)
corner.save(out / "lip_signature_zoom.png")
print(f"signature zoom: {corner.size}")
