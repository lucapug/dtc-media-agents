"""Canonical text of each cell's output, read from a headless `marimo export html` file: the port
side of the 4.3 gate.

    python marimo_outputs.py <export.html> <out.txt>
"""
import html
import json
import re
import sys

page = open(sys.argv[1]).read()
scripts = re.findall(r'<script data-marimo="true">(.*?)</script>', page, re.S)
state = [s for s in scripts if "Object.freeze(" in s and '"session"' in s][-1]
start = state.find("Object.freeze(") + len("Object.freeze(")
mount, _ = json.JSONDecoder().raw_decode(state[start:])
cells = {c["id"]: c for c in mount["notebook"]["cells"]}


def text_of(data):
    """Data of one output as text: HTML is reduced to its text, tags -> newlines."""
    if "text/html" in data:
        stripped = re.sub(r"<(br|/p|/tr|/div|/pre|/li|/h\d)[^>]*>", "\n", data["text/html"])
        stripped = re.sub(r"<(td|th)[^>]*>", " | ", stripped)
        return html.unescape(re.sub(r"<[^>]+>", "", stripped)).strip()
    return "\n".join(d for d in data.values() if isinstance(d, str))


lines = []
for index, cell in enumerate(mount["session"]["cells"]):
    code = cells[cell["id"]]["code"]
    if not re.search(r"^\s*mo\.md\(", code, re.M) or cell["outputs"]:
        pass
    lines.append(f"=== cell {index} {cell['id']}")
    got = []
    for entry in cell["console"]:
        got.append("[console] " + str(entry.get("text", entry)).rstrip("\n"))
    for out in cell["outputs"]:
        if out["type"] == "data":
            mimetype = next(iter(out["data"]))
            got.append(f"[{mimetype}] " + text_of(out["data"]) if mimetype != "image/png" else "[image/png]")
        else:
            got.append(f"[{out['type']}] " + json.dumps(out)[:2000])
    lines += got or ["(no output)"]
open(sys.argv[2], "w").write("\n".join(lines) + "\n")
