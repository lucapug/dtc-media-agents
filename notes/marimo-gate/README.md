# Gate for the marimo ports of the course notebooks

One-off checks that compare a `-marimo.py` port with the official `.ipynb`. They are not
tests and stay out of the pytest suite. Run from the repository root, with the lesson's
services up (for 4.3: a local MLflow on an empty store, so that both runs load the same
traces).

```bash
# 1. official, executed
MLFLOW_TRACKING_URI=http://127.0.0.1:5050 uv run --extra notebooks --extra tracing \
  jupyter nbconvert --to notebook --execute --output /tmp/official.ipynb \
  04-evaluation-observability-production/code/nb-tracing-mlflow.ipynb
# 2. port, headless (same empty store: restart MLflow first, loading twice loads nothing new)
MLFLOW_TRACKING_URI=http://127.0.0.1:5050 uv run --extra notebooks --extra tracing \
  marimo export html 04-evaluation-observability-production/code/nb-tracing-mlflow-marimo.py -o /tmp/port.html
# 3. compare (in the repo environment: markdown blocks are rendered with marimo)
uv run --extra notebooks --extra tracing python notes/marimo-gate/compare_outputs.py \
  /tmp/official.ipynb /tmp/port.html
```

For lesson 4.4 no service is needed: drop `MLFLOW_TRACKING_URI`, and delete
`runs/04-evaluation-observability-production/m3-fake/` before each of the two runs, so both read the
run's files and neither finds an earlier `slo.md` or `readiness.md`.

`compare_outputs.py` prints `GATE: IDENTICAL` and exits 0 when every text block is equal,
every DataFrame matches cell by cell and every markdown block matches. It normalizes three things that no port can
change: the timestamp in MLflow's log line, where the pretty printer breaks a dict's
lines, and the tables, of which a static export embeds the first ten rows (the total row
count is compared too). A markdown block the notebook displays (`slo.md`, `licences.md`) is
rendered with marimo and compared with the official one; the timestamp of the secrets scan is
ignored. Images are compared by count. The port's lesson-prose cells are skipped: in the official
notebook they are markdown cells with no output.

`official_outputs.py <official.ipynb> <out.txt>` and `port_outputs.py <port.html> <out.txt>`
write each notebook's outputs as text, to read them side by side.

Before these, the first three steps of the gate: `marimo check` clean, `uvx ruff check`
with only the wanted B018, and the headless export running without errors.
