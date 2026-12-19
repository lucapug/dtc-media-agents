"""Prepare the 200 HW3 orders: fill wish, greeting and prompt with the approved
storybook formula, then validate every row against the Module 1 worker's own
KidProfile (the same validation the worker runs at load time).

    .venv/bin/python hw3/prepare_orders.py

Reads examples/mediafactory/data/kids.csv (id,name,age,wishlist) and writes
hw3/orders.csv (id,name,age,wishlist,wish,greeting,prompt). Deterministic:
pure string templates with {name}/{age}/{wishlist} slots, no LLM anywhere.
"""

import csv
import sys
from pathlib import Path

HW = Path(__file__).resolve().parent
REPO = HW.parent
sys.path.insert(0, str(REPO / "01-consistent-media-generation-on-serverless-gpus" / "code"))

from batch_inference import KidProfile  # noqa: E402

SOURCE = REPO / "examples" / "mediafactory" / "data" / "kids.csv"
TARGET = HW / "orders.csv"
FIELDS = ["id", "name", "age", "wishlist", "wish", "greeting", "prompt"]

# The approved formula, version 2 (19 dic 2026, after run v1 tripped the 0.70
# acceptance floor at 5% PASS): v1's scene (open book, star-patterned blanket)
# invited lettering-like props and Sana added corner artist signatures — 190/200
# RETRYs cited them. v2 drops the book-ish props, makes the gift emphatically
# the single lit hero, and closes with explicit anti-signature negatives. The
# judge brief in hw3/scripts/judge.py judges ONLY the checklist (must-show /
# must-not-show), never the scene text.
WISH_TEMPLATE = (
    "Dear {name}, at {age} every story starts with a wish. I heard you wished "
    "for {wishlist} — this story was written just for you."
)
GREETING_TEMPLATE = "Happy reading, {name}! The story of {wishlist} is waiting for you."
PROMPT_TEMPLATE = (
    "A magical storybook illustration, centered composition. The single hero object, "
    "centered and brightly lit: {wishlist}. Around it: a cozy storybook bedroom at night, "
    "soft warm golden light, gentle shadows. Warm, vibrant colors, whimsical "
    "children's-book art style. Absolutely no text, no letters, no numbers, no signatures, "
    "no watermarks, no artist marks, no borders, no people, no faces, no logos, "
    "no brand names."
)


def build_row(order: dict) -> dict:
    """Fill the three worker text fields for one order with the approved formula."""
    slots = {key: order[key].strip() for key in ("name", "age", "wishlist")}
    return {
        "id": order["id"],
        **slots,
        "wish": WISH_TEMPLATE.format(**slots),
        "greeting": GREETING_TEMPLATE.format(**slots),
        "prompt": PROMPT_TEMPLATE.format(**slots),
    }


def main() -> None:
    with SOURCE.open(newline="", encoding="utf-8") as stream:
        orders = list(csv.DictReader(stream))
    rows = [build_row(order) for order in orders]
    for row in rows:
        KidProfile.model_validate(row)  # the worker's own validation, up front
    with TARGET.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(rows)} orders written to {TARGET.relative_to(REPO)} · every row KidProfile OK")
    for row in rows[:2]:
        print(f"\n  {row['id']} {row['name']} ({row['age']}) — {row['wishlist']}")
        print(f"    wish:     {row['wish']}")
        print(f"    greeting: {row['greeting']}")
        print(f"    prompt:   {row['prompt']}")


if __name__ == "__main__":
    main()
