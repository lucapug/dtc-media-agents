"""Text of a notebook's outputs per code cell, for the byte diff of the 4.3 gate."""
import json, sys
nb = json.load(open(sys.argv[1]))
out = []
for i, c in enumerate(nb["cells"]):
    if c["cell_type"] != "code":
        continue
    out.append(f"=== cell {i}")
    for o in c.get("outputs", []):
        if o.get("output_type") == "stream":
            out.append(o["text"] if isinstance(o["text"], str) else "".join(o["text"]))
        elif "data" in o:
            d = o["data"]
            t = d.get("text/plain", ""); out.append(t if isinstance(t, str) else "".join(t))
        elif o.get("output_type") == "error":
            out.append("ERROR " + o["ename"] + ": " + o["evalue"])
    if c.get("execution_count") is not None and not c.get("outputs"):
        out.append("(no output)")
open(sys.argv[2], "w").write("\n".join(out) + "\n")
