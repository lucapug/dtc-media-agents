"""The byte gate of the 4.3 marimo port: outputs of the official executed notebook against those of
the marimo export. Text blocks must be equal; DataFrames are compared cell by cell.

    python compare.py official.ipynb port.html
"""
import html
import json
import math
import re
import sys

TS = re.compile(r"^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d INFO ", re.M)


def same(a, b):
    """Official cell text `a` against the port's value `b` (numbers, NaN, None, text)."""
    if b is None:
        return a in {"None", "NaN", ""}
    if isinstance(b, bool):
        return a == str(b)
    if isinstance(b, (int, float)):
        try:
            x = float(a)
        except ValueError:
            return False
        if math.isnan(x) and math.isnan(b):
            return True
        if "e" not in a:  # shown with fixed decimals: equal at the precision pandas printed
            return f"{b:.{len(a.split('.')[1]) if '.' in a else 0}f}" == a
        return x == b
    return a == str(b)


def official(nb):
    """Per code cell: text blocks and tables (rows of cell texts)."""
    cells = []
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        texts, tables, images, markdowns = [], [], 0, []
        for o in c.get("outputs", []):
            if o.get("output_type") == "stream":
                t = o["text"] if isinstance(o["text"], str) else "".join(o["text"])
                t = TS.sub("<ts> INFO ", t)
                if t.strip():
                    texts.append(t)
            elif "data" in o:
                d = {k: (v if isinstance(v, str) else "".join(v)) for k, v in o["data"].items()}
                if "image/png" in d:
                    images += 1
                elif "<table" in d.get("text/html", ""):
                    rows = [
                        [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
                        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", d["text/html"], re.S)[1:]
                    ]
                    body = rows[1:] if rows and "" in rows[0] else rows  # index-name header row
                    if body and all(r[0] == str(i) for i, r in enumerate(body)):  # a plain RangeIndex
                        body = [r[1:] for r in body]
                    tables.append(body)
                elif "text/markdown" in d:
                    markdowns.append(d["text/markdown"])
                elif "text/plain" in d:
                    texts.append(d["text/plain"] if isinstance(d["text/plain"], str) else "".join(d["text/plain"]))
        cells.append({"texts": texts, "tables": tables, "images": images, "markdowns": markdowns})
    return cells


def port(page):
    state = [s for s in re.findall(r'<script data-marimo="true">(.*?)</script>', page, re.S) if '"session"' in s][-1]
    mount, _ = json.JSONDecoder().raw_decode(state[state.find("Object.freeze(") + 14 :])
    code_of = {c["id"]: c["code"] for c in mount["notebook"]["cells"]}
    cells = []
    for c in mount["session"]["cells"]:
        if re.match(r'\s*mo\.md\(\s*"""', code_of[c["id"]]):
            continue  # lesson prose: in the official notebook it is a markdown cell, with no output
        texts, tables, images, markdowns = [], [], 0, []
        for e in c["console"]:
            texts.append(TS.sub("<ts> INFO ", str(e.get("text", e))).rstrip("\n"))
        for o in c["outputs"]:
            d = o.get("data", {})
            if "image/png" in d:
                images += 1
                continue
            h = d.get("text/html", "")
            if "text/markdown" in d:
                markdowns.append(d["text/markdown"])
                continue
            stacked = re.search(r'<span class="markdown [^"]*">(.*?)</span></div>\s*$', h, re.S)
            if stacked:  # a markdown block stacked under text blocks in one output
                markdowns.append(f'<span class="markdown prose dark:prose-invert contents">{stacked.group(1)}</span>')
            if "data:image/png" in h:
                images += h.count("data:image/png")
                continue
            for m in re.finditer(r"<marimo-table[^>]*data-data='([^']*)'", h):
                inner = json.loads(html.unescape(m.group(1)))  # a JSON string, with NaN for missing numbers
                total = int(re.search(r"data-total-rows='(\d+)'", m.string[m.start():m.end()+400]).group(1))
                # A static export embeds one table page (10 rows); the interactive table holds them all.
                tables.append((total, json.loads(re.sub(r"(?<=:)NaN(?=[,}])", "null", inner))))
            h = re.sub(r"<marimo-ui-element.*?</marimo-ui-element>", "", h, flags=re.S)
            for m in re.finditer(r"<pre[^>]*>(.*?)</pre>", h, re.S):
                t = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
                if t.strip():
                    texts.append(t)
        cells.append({"texts": texts, "tables": tables, "images": images, "markdowns": markdowns})
    return cells


def rendered(source):
    """Official markdown shown with IPython's Markdown, rendered the way marimo renders it."""
    import marimo as mo

    return mo.md(source)._repr_html_()


a, b = official(json.load(open(sys.argv[1]))), port(open(sys.argv[2]).read())
off = [c for c in a if c["texts"] or c["tables"] or c["images"] or c["markdowns"]]
prt = [c for c in b if c["texts"] or c["tables"] or c["images"] or c["markdowns"]]
ok = len(off) == len(prt)
print(f"official: {len(off)} cells with output | port: {len(prt)}")
for i, (x, y) in enumerate(zip(off, prt)):
    tx = ["\n".join(t.rstrip("\n") for t in x["texts"])]
    ty = ["\n".join(t.rstrip("\n") for t in y["texts"])]  # one cell's printed output is one block
    SCANNED = re.compile(r'"scanned_at": "[^"]+"')  # the scan's own timestamp
    tx = [SCANNED.sub('"scanned_at": "<ts>"', t) for t in tx]
    ty = [SCANNED.sub('"scanned_at": "<ts>"', t) for t in ty]
    if len(tx) == len(ty) and all(re.sub(r"\s+", " ", x) == re.sub(r"\s+", " ", y) for x, y in zip(tx, ty)):
        tx = ty  # a dict shown by a pretty printer: same repr, other line breaks
    if tx != ty:
        ok = False
        print(f"MISMATCH text, output cell {i}:\n  official={tx}\n  port    ={ty}")
    if len(x["tables"]) != len(y["tables"]):
        ok = False
        print(f"MISMATCH table count, output cell {i}: {len(x['tables'])} vs {len(y['tables'])}")
    for rows, (total, data) in zip(x["tables"], y["tables"]):
        if len(rows) != total or len(data) != min(len(rows), 10):
            ok = False
            print(f"MISMATCH row count: {len(rows)} vs {total} ({len(data)} embedded)")
        for r, rec in zip(rows, data):
            vals = list(rec.values())
            if len(r) != len(vals) or not all(same(p, q) for p, q in zip(r, vals)):
                ok = False
                print(f"MISMATCH row: official={r} port={rec}")
    tidy = lambda m: re.sub(r"\s+", " ", re.sub(r' id="[^"]*"', "", m)).strip()
    mx = [tidy(rendered(m)) for m in x["markdowns"]]
    my = [tidy(m) for m in y["markdowns"]]
    if mx != my:
        ok = False
        print(f"MISMATCH markdown, output cell {i}: {len(mx)} vs {len(my)} blocks")
        for p, q in zip(mx, my):
            if p != q:
                k = next((n for n, (c1, c2) in enumerate(zip(p, q)) if c1 != c2), min(len(p), len(q)))
                print(f"  first difference at {k}: official=...{p[max(0, k - 80):k + 160]!r} port=...{q[max(0, k - 80):k + 160]!r}")
    if x["images"] != y["images"]:
        ok = False
        print(f"MISMATCH images, output cell {i}: {x['images']} vs {y['images']}")
print("GATE:", "IDENTICAL" if ok else "DIFFERENT")
for i, (x, y) in enumerate(zip(off, prt)):
    print(f"  cell {i}: {len(x['texts'])} text blocks, {len(x['tables'])} tables, {x['images']} images, {len(x['markdowns'])} markdown blocks")
sys.exit(0 if ok else 1)
