# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "matplotlib",
#     "pydantic",
# ]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App()


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(r"""
    # Cost per asset: Santa's cards

    Run this notebook on your **laptop**. No GPU and no credits needed. It follows the guide, [05-measuring-costs.md](../05-measuring-costs.md), section by section, and draws the same charts.

    It reads batch runs that made Santa's animated greeting cards for 20 kids, on three GPUs. It turns the run times into a cost per card, first at **regular** prices, then at **spot** prices. Then it compares the most expensive step with a per-call API for the same model.

    You're done when you have:

    - the per-step table for one run: each model's load time and the median time per card;
    - the cost per card at N = 1, 10, 20 and 200 at regular prices, extrapolated from that one run;
    - the cost per card on each GPU;
    - what spot prices change;
    - a breakeven N for the clip step against a per-call API for the same model, at regular and spot prices.

    You don't run anything new: one run is enough, ours or your own lesson 04 run (section 7), and the other GPUs are our runs. Section 7 runs your own lesson 04 run through the same steps.

    > **marimo port of `nb-measuring-costs.ipynb`.** Same steps, same helper modules (`costs.py`, `common.py`, `models.py`), same saved runs. What changed to satisfy marimo: the chart cells return the `Figure` from `costs.*_chart(...)` instead of calling `plt.show()`; the two cells that both defined `cost` are renamed `cost_main` and `cost_n`; loop and throwaway variables are cell-local (`_n`, `_gpu`, ...); the spot-price fetch is guarded, so opening the app offline prints a note instead of failing; section 7's `MY_METRICS` default is anchored to the saved `h100.json` via `RUNS_DIR` instead of a cwd-relative path. And unlike the lesson-02 port, reactivity costs nothing here: every cell is free to re-run, so stale cells are never a bill.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    > ⚠️ **Read this first**
    >
    > 💸 **Prices here are examples only.** They come from our runs and price checks on the dates shown, and what you pay can differ: prices change, and spot prices can change every 15 minutes. For real prices, see [Compute pricing](https://docs.nebius.com/compute/resources/pricing) and [spot prices](https://docs.nebius.com/signup-billing/spot-prices).
    >
    > ⚠️ **Remove all running resources after the lesson to prevent bills.** Stop or delete every Endpoint, Job and DevLab you started, even after a failed run, and delete bucket data you no longer need. An Endpoint or DevLab keeps billing while it runs, even when idle.
    """)
    return


@app.cell
def _():
    import json
    import statistics
    import sys
    import urllib.request
    from pathlib import Path

    _module = "01-consistent-media-generation-on-serverless-gpus"
    _candidates = [Path.cwd(), Path.cwd() / "code", Path.cwd() / _module / "code"]
    _found = [p for p in _candidates if (p / "common.py").is_file()]
    assert _found, "Run this app from the repository (its code/ folder, the module folder or the repo root)"
    CODE = _found[0].resolve()
    RUNS_DIR = CODE.parent / "assets" / "example_runs"
    sys.path.insert(0, str(CODE))

    import costs  # cost helpers and the guide's charts
    from common import calculate_cost
    from models import WAN_I2V

    return RUNS_DIR, WAN_I2V, calculate_cost, costs, json, statistics, urllib


@app.cell
def _(mo):
    mo.md(r"""
    ## 0. Prices and assumptions

    Update this section first. The guide explains these prices in its own "Prices and assumptions" section; the notebook needs them first, because every cost below comes from this one cell. When prices change, update the cell and run the notebook again.

    - **Regular:** the on-demand price from [Compute pricing](https://docs.nebius.com/compute/resources/pricing). H100, H200 and RTX PRO 6000 list one price per GPU hour.
    - **Spot:** the price for preemptible GPUs, which our example runs used. It can change as often as every 15 minutes and isn't capped: it can rise above the regular price ([Compute pricing](https://docs.nebius.com/compute/resources/pricing)). A [pricing policy](https://docs.nebius.com/signup-billing/pricing-policy) sets a max price. A spot price here is a snapshot: what a run paid can differ. Read it from the [spot-price API](https://docs.nebius.com/signup-billing/spot-prices) (the next cell prints it).
    - **API:** one per-call price for the same model as our clip step, Wan 2.2 A14B image-to-video, from fal's model page. We compare the clip step only.

    `metrics_batch.json` starts when the worker starts. The time before it, from **Create** until the container runs, is the startup. It isn't in the file, so we type it here: one H100 Job measured it on 2026-11-14.
    """)
    return


@app.cell
def _():
    PRICE_DATE = "2026-11-15"  # when the prices below were read
    SPOT_SNAPSHOT = "2026-11-14T15:05Z"  # snapshotTime the spot-price API returned that day

    # USD per hour for one GPU and the preset the run used
    PRICES = {
        "H100": {
            "file": "h100.json",
            "platform": "gpu-h100-sxm",
            "region": "eu-north1",
            "regular": 4.50,
            "spot": 2.07,
        },
        "H200": {
            "file": "h200.json",
            "platform": "gpu-h200-sxm",
            "region": "eu-north1",
            "regular": 5.40,
            "spot": 2.48,
        },
        # RTX PRO 6000 (gpu-rtx6000-a): our run was in uk-south2
        "RTX PRO 6000": {
            "file": "rtx-pro-6000.json",
            "platform": "gpu-rtx6000-a",
            "region": "uk-south2",
            "regular": 1.80,
            "spot": 1.38,
        },
    }

    # Per-call API for the clip step: the same model, Wan 2.2 A14B image-to-video
    API = {
        "provider": "fal",
        "model": "fal-ai/wan/v2.2-a14b/image-to-video",
        "link": "https://fal.ai/models/fal-ai/wan/v2.2-a14b/image-to-video",
        "resolution": "480p",
        "usd_per_video_s": 0.04,  # 480p; the page lists 0.06 for 580p and 0.08 for 720p
        "frames_per_video_s": 16,  # fal counts video seconds at 16 frames per second
        "checked": "2026-11-15",
    }

    T_START_S = 157.7  # s, Create -> container running; one H100 Job, 2026-11-14
    MAIN_GPU = "H100"  # the run sections 1 to 4.2 use
    return API, MAIN_GPU, PRICES, PRICE_DATE, SPOT_SNAPSHOT, T_START_S


@app.cell
def _(PRICES, json, urllib):
    # Optional: today's spot prices for the platforms above, to update PRICES.
    # Cloudflare rejects urllib's default User-Agent (error 1010).
    # marimo port note: guarded, so opening the app offline prints a note instead of failing.
    try:
        _url = "https://api.nebius.cloud/billing/v1alpha1/spot-price"
        _request = urllib.request.Request(_url, headers={"User-Agent": "course-notebook"})
        with urllib.request.urlopen(_request, timeout=30) as _response:
            _spot = json.load(_response)
        _platforms = {p["platform"] for p in PRICES.values()}
        print("snapshot:", _spot["snapshotTime"])
        for _item in _spot["items"]:
            if _item["computeInstance"]["platform"] in _platforms:
                _price = _item["price"]
                print(
                    f"{_item['computeInstance']['platform']:<15}{_item['region']:<13}"
                    f"{_price['value']} {_price['currency']} per {_price['unitTitle']}, "
                    f"since {_item['effectiveTime']}"
                )
    except Exception as exc:
        print(f"spot-price fetch skipped ({type(exc).__name__}: {exc}) — update PRICES by hand if needed")
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 1. The example runs

    `metrics_batch.json` is written by the worker inside the Job. For each step it has the model load time (`load_s`) and the time for each kid (`latency_s`). The startup isn't in the file: section 0 adds it as `T_START_S`.

    To put your own lesson 04 run through the same steps, use section 7.
    """)
    return


@app.cell
def _(MAIN_GPU, PRICES, RUNS_DIR, costs):
    def load_run(gpu: str) -> dict:
        """Read one of our runs from assets/example_runs/."""
        return costs.read_run(RUNS_DIR / PRICES[gpu]["file"])

    m = load_run(MAIN_GPU)
    steps = m["steps"]
    print(f"{m['n']} kids on {m['gpu']}, steps: {', '.join(steps)}")
    print(f"worker runtime: {m['runtime_s']:.1f} s, started {m['started_at']}")
    return load_run, steps


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. Where the time goes

    Each step loads its model **once** (`load_s`), then makes one asset per kid (`latency_s`). We use the median per kid: the first asset of each model is slower (warm-up), and the median keeps that out of the per-card time.

    The card and mix steps run on the CPU, but inside the same GPU VM, so they bill at the GPU price too.
    """)
    return


@app.cell
def _(T_START_S, costs, statistics, steps):
    per_card = costs.card_times(steps)  # one card = the sum of its step times
    t_gen = statistics.median(per_card)
    t_load = costs.model_loads(steps)  # raises if a GPU step has no load time
    t_fixed = T_START_S + t_load

    costs.print_steps(steps)
    print(
        f"\nfixed, once per run: startup {T_START_S:.1f} s + model loads {t_load:.1f} s "
        f"= {t_fixed:.1f} s"
    )
    print(f"marginal, once per card: median {t_gen:.1f} s")
    return per_card, t_fixed, t_gen, t_load


@app.cell
def _(costs, steps):
    costs.time_chart(steps)
    return


@app.cell
def _(mo):
    mo.md(r"""
    How much of the billed time is the fixed part, for a run of N cards? No price needed yet: these are GPU-seconds.
    """)
    return


@app.cell
def _(t_fixed, t_gen):
    for _n in (1, 10, 20, 200):
        _billed = t_fixed + _n * t_gen
        print(f"N={_n:<4} billed ≈ {_billed / 60:6.1f} min, fixed part {100 * t_fixed / _billed:5.1f}%")
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. From time to money

    Every cost below is a projection: what a run costs at a given price, from its times. What you actually paid is in **Billing → Usage**.

    - Marginal cost per card: `c = rate × t_gen`.
    - Fixed cost per run: `F = rate × (t_start + t_load)`.
    - Total per card for N cards: `F / N + c`.
    - Breakeven against a per-call API at `p` per asset: `N = ceil(F / (p − c))`. If `p ≤ c`, there's no finite breakeven: self-hosting never wins. `calculate_cost` returns `0` for that case, and the notebook prints "never (0)"; the homework uses `0` the same way.

    **Assumptions:** the run is one Job, as in `metrics_batch.json`: one startup, billed in full, then the cards one after another.
    **Left out:** the container disk, the first-asset warm-up, failed or retried runs, engineering and ops time, bucket storage and egress, and quality differences against an API. Each one makes self-hosting look cheaper than it is.

    `c` is the *marginal* cost, never "the cost per card": with N = 1, the fixed part is most of the bill. `calculate_cost()` in `common.py` does this arithmetic for every section below. Here it is for 20 cards:
    """)
    return


@app.cell
def _(
    MAIN_GPU,
    PRICES,
    PRICE_DATE,
    T_START_S,
    calculate_cost,
    per_card,
    t_load,
):
    rate = PRICES[MAIN_GPU]["regular"]
    cost_main = calculate_cost(T_START_S, t_load, per_card, rate, counts=(20,))
    F, c = cost_main["fixed_run_usd"], cost_main["marginal_compute_usd"]
    print(f"{MAIN_GPU}, regular price {rate:.2f} USD/h ({PRICE_DATE}): F = ${F:.2f}, c = ${c:.4f}")
    print(f"N=20: ${F:.2f} / 20 + ${c:.4f} = ${F / 20 + c:.4f} per card")
    return (rate,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 4. The analysis at regular prices

    Regular prices are fixed, so the numbers stay comparable from day to day.

    ### 4.1 Batch size and what to optimize

    The cost per card for N cards in one run, and what 200,000 cards would take on one GPU:
    """)
    return


@app.cell
def _(MAIN_GPU, PRICE_DATE, T_START_S, costs, rate, steps, t_fixed, t_gen):
    cost_n = costs.card_cost(steps, T_START_S, rate)
    print(
        f"{MAIN_GPU}, regular price {rate:.2f} USD/h ({PRICE_DATE}): "
        f"c = ${cost_n['marginal_compute_usd']:.4f} (marginal), F = ${cost_n['fixed_run_usd']:.2f}"
    )
    for _n, _usd in cost_n["projected_compute_usd_per_asset"].items():
        print(f"  N={_n:<4} ${_usd:.4f} per card, ${_usd * int(_n):.2f} for the run")

    _santa = 200_000
    print(
        f"\n{_santa:,} cards on one {MAIN_GPU}: {_santa * t_gen / 3600:,.0f} GPU-hours, "
        f"${(t_fixed + _santa * t_gen) * rate / 3600:,.0f}"
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    Each change below moves one term of `F / N + c`. The scenarios are best cases, not measurements: Module 3 measures them.

    - **Weights already on disk**, cached or baked in: removes most of the clip step's load time from `F`. Best case: clip load = 0.
    - **A faster clip**, from fewer steps or frames, a faster kernel or another GPU: shrinks `c`. Here: twice as fast.
    """)
    return


@app.cell
def _(MAIN_GPU, T_START_S, calculate_cost, rate, steps, t_gen, t_load):
    clip = steps["clip"]
    _scenarios = {
        "as measured": (t_load, t_gen),
        "clip weights already on disk": (t_load - clip["load_s"], t_gen),
        "clip twice as fast": (t_load, t_gen - clip["median_s"] / 2),
    }
    print(f"{MAIN_GPU}, regular price")
    for _name, (_load, _gen) in _scenarios.items():
        _per_10 = calculate_cost(T_START_S, _load, [_gen], rate, counts=(10,))
        print(f"{_name:<30} N=10: ${_per_10['projected_compute_usd_per_asset']['10']:.3f} per card")
    print(f"the two changes save the same at N ≈ {clip['load_s'] / (clip['median_s'] / 2):.0f}")
    return (clip,)


@app.cell
def _(T_START_S, costs, rate, steps):
    costs.cost_vs_n_chart(steps, T_START_S, rate)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### 4.2 Parallel workers

    Every worker pays `F` again: you buy wall time with money. 200 cards, split evenly across K workers that run fully in parallel:
    """)
    return


@app.cell
def _(T_START_S, clip, rate, t_fixed, t_gen, t_load):
    _n_cards = 200
    _t_fixed_cached = T_START_S + t_load - clip["load_s"]  # best case: clip weights already on disk
    for _k in (1, 4, 10):
        _wall_h = (t_fixed + _n_cards * t_gen / _k) / 3600
        _usd = rate / 3600 * (_k * t_fixed + _n_cards * t_gen)
        _usd_cached = rate / 3600 * (_k * _t_fixed_cached + _n_cards * t_gen)
        print(
            f"K={_k:<3} wall time {_wall_h:4.1f} h, cost ${_usd:.2f} (${_usd_cached:.2f} with cached clip weights)"
        )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### 4.3 Same cards, different GPUs

    The same worker image and the same 20 kids, run once on each GPU. Cost per asset is price × time: a slower GPU can make a cheaper card. A run without all six steps is skipped.

    `gpu_costs()` returns the numbers for one GPU at one price; section 5 reuses it for spot prices.
    """)
    return


@app.cell
def _(PRICES, PRICE_DATE, T_START_S, costs, load_run, statistics):
    def gpu_costs(gpu: str, pricing: str) -> dict | None:
        """Card costs for one GPU's run at 'regular' or 'spot' prices; None if a step is missing."""
        s = load_run(gpu)["steps"]
        if set(s) != costs.ALL_STEPS:
            return None
        usd_h = PRICES[gpu][pricing]
        card = costs.card_cost(s, T_START_S, usd_h, counts=(20, 200))
        card_s = statistics.median(costs.card_times(s))
        return {
            "usd_h": usd_h,
            "clip_load_s": s["clip"]["load_s"],
            "card_s": card_s,
            "c": card["marginal_compute_usd"],
            "n20": card["projected_compute_usd_per_asset"]["20"],
            "n200": card["projected_compute_usd_per_asset"]["200"],
            "santa": (T_START_S + costs.model_loads(s) + 200_000 * card_s) * usd_h / 3600,
        }

    print(f"regular prices, {PRICE_DATE}")
    print(f"{'GPU':<14}{'USD/h':>7}{'clip load s':>13}{'card s':>8}{'c':>9}{'N=20':>9}{'N=200':>9}")
    for _gpu in PRICES:
        _r = gpu_costs(_gpu, "regular")
        if _r is None:
            print(f"{_gpu:<14}not all six steps, skipped")
            continue
        print(
            f"{_gpu:<14}{_r['usd_h']:>7.2f}{_r['clip_load_s']:>13.0f}{_r['card_s']:>8.1f}"
            f"{_r['c']:>9.4f}{_r['n20']:>9.4f}{_r['n200']:>9.4f}"
        )
    return (gpu_costs,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 5. What spot prices change

    Preemptible GPUs bill at the spot price. It's usually below the regular price, but how far below differs by GPU and region, and it moves during the day. It isn't capped: it can rise above the regular price unless you set a max price in a pricing policy. Nebius can also take a preemptible GPU back: the Job ends in `ERROR`, and a rerun pays the fixed part again.

    The same numbers as section 4.3, at the spot snapshot in "Prices and assumptions". These are projections at that snapshot, not what the runs paid:
    """)
    return


@app.cell
def _(PRICES, PRICE_DATE, SPOT_SNAPSHOT, gpu_costs):
    print(f"spot snapshot {SPOT_SNAPSHOT} vs regular, {PRICE_DATE}")
    print(
        f"{'GPU':<14}{'regular':>9}{'spot':>7}{'saving':>8}{'c reg':>9}{'c spot':>9}"
        f"{'N=20 reg':>10}{'N=20 spot':>11}{'200k reg':>10}{'200k spot':>11}"
    )
    spot_rows = []
    for _gpu in PRICES:
        _reg, _spt = gpu_costs(_gpu, "regular"), gpu_costs(_gpu, "spot")
        if _reg is None:
            continue
        spot_rows.append((_gpu, _reg["c"], _spt["c"]))
        _saving = 1 - _spt["usd_h"] / _reg["usd_h"]
        print(
            f"{_gpu:<14}{_reg['usd_h']:>9.2f}{_spt['usd_h']:>7.2f}{_saving:>8.0%}"
            f"{_reg['c']:>9.4f}{_spt['c']:>9.4f}{_reg['n20']:>10.4f}{_spt['n20']:>11.4f}"
            f"{_reg['santa']:>10,.0f}{_spt['santa']:>11,.0f}"
        )

    _cheapest = {
        pricing: min(
            (g for g in PRICES if gpu_costs(g, pricing)), key=lambda g: gpu_costs(g, pricing)["c"]
        )
        for pricing in ("regular", "spot")
    }
    print(
        f"\nlowest marginal cost per card: {_cheapest['regular']} at regular prices, "
        f"{_cheapest['spot']} at spot prices"
    )
    return (spot_rows,)


@app.cell
def _(costs, spot_rows):
    costs.spot_chart(spot_rows)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 6. Self-hosted vs the API: the clip step

    The clip is most of the card's cost, so we compare that step, and only that step: the API sells the same model, Wan 2.2 A14B image-to-video. `F` is the startup plus the clip model's load, and `c` is the median clip time. A one-step run has the same shape as any single-model run: one model, one load, N assets.

    The API prices per **video second** by resolution, counted at 16 frames per second. Our clip is 480p and 81 frames. The price is the one in "Prices and assumptions", checked on the date there; the provider can change it at any time.
    """)
    return


@app.cell
def _(API, MAIN_GPU, PRICES, T_START_S, WAN_I2V, costs, steps):
    p = costs.api_price_per_clip(API, WAN_I2V.num_frames)
    print(
        f"API: {API['provider']} {API['model']}, {API['resolution']}, "
        f"${API['usd_per_video_s']} per video s x {WAN_I2V.num_frames / API['frames_per_video_s']:.2f} s "
        f"= ${p:.4f} per clip (checked {API['checked']}, {API['link']})"
    )

    for _pricing in ("regular", "spot"):
        _clip_cost = costs.clip_cost(steps, T_START_S, PRICES[MAIN_GPU][_pricing], p)
        print(
            f"\nself-hosted clip on {MAIN_GPU}, {_pricing} price: "
            f"c = ${_clip_cost['marginal_compute_usd']:.4f}, F = ${_clip_cost['fixed_run_usd']:.2f}"
        )
        for _n, _usd in _clip_cost["projected_compute_usd_per_asset"].items():
            print(f"  N={_n:<4} ${_usd:.4f} per clip vs API ${p:.4f}")
        print(f"  breakeven: {_clip_cost['breakeven_assets'] or 'never (0)'} clips per run")
    return (p,)


@app.cell
def _(MAIN_GPU, PRICES, T_START_S, costs, p, steps):
    _rates = {pricing: PRICES[MAIN_GPU][pricing] for pricing in ("regular", "spot")}
    costs.breakeven_chart(steps["clip"], T_START_S, _rates, p, gpu=MAIN_GPU)
    return


@app.cell
def _(mo):
    mo.md(r"""
    The breakeven also depends on the GPU. Every run with a clip step, at both prices:
    """)
    return


@app.cell
def _(PRICES, T_START_S, costs, load_run, p):
    print(f"{'GPU':<14}{'median clip s':>15}{'regular':>9}{'spot':>6}")
    for _gpu in PRICES:
        _run_steps = load_run(_gpu)["steps"]
        if "clip" not in _run_steps:
            continue
        _reg, _spt = (
            costs.clip_cost(_run_steps, T_START_S, PRICES[_gpu][pricing], p)["breakeven_assets"]
            for pricing in ("regular", "spot")
        )
        print(f"{_gpu:<14}{_run_steps['clip']['median_s']:>15.1f}{_reg or 'never':>9}{_spt or 'never':>6}")
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 7. Your lesson 04 run (practice)

    Your lesson 04 Job wrote `metrics_batch.json` next to the cards in your bucket. If it's still there, download it.

    Set `MY_METRICS` to its path and run the next cell. It splits your run the same way as sections 2 to 4, then projects the cost per card at N = 1, at your run's N and at N = 1000, and the clip breakeven against fal.

    Two things aren't in the file:

    - **The startup.** `MY_T_START` defaults to our 157.7 s. Yours is `created_at` → `started_at` in `nebius ai job get <job_ID> --format json`.
    - **The price.** `MY_RATE` defaults to the section 0 price for the platform in your file: spot for a preemptible run, regular otherwise. Set it to the rate your run paid if you know it.
    """)
    return


@app.cell
def _(PRICES, RUNS_DIR, T_START_S, costs, statistics):
    # TODO: Replace with your own metrics_batch.json path
    MY_METRICS = RUNS_DIR / "h100.json"  # path to your lesson 04 metrics_batch.json
    MY_T_START = None  # s, Create -> container running; None uses our T_START_S
    MY_RATE = 1.5  # USD per hour your run paid; None uses section 0's price for the file's platform

    # Run cell to calculate the cost per card for your run
    mine = costs.read_run(MY_METRICS)
    my_steps = mine["steps"]
    my_start = T_START_S if MY_T_START is None else MY_T_START
    if MY_RATE is None:
        my_rate, _rate_from = costs.rate_for(mine, PRICES)  # section 0's price for the file's platform
    else:
        my_rate, _rate_from = MY_RATE, "MY_RATE"

    print(
        f"{mine['n']} cards on {mine['gpu']}, {mine.get('region', '?')}, "
        f"billing {mine.get('billing', '?')}, steps: {', '.join(my_steps)}"
    )
    costs.print_steps(my_steps)
    print(
        f"\nstartup {my_start:.1f} s ({'our measurement' if MY_T_START is None else 'yours'}), "
        f"model loads {costs.model_loads(my_steps):.1f} s, "
        f"median per card {statistics.median(costs.card_times(my_steps)):.1f} s"
    )

    my_cost = costs.card_cost(my_steps, my_start, my_rate, counts=(1, mine["n"], 1000))
    print(
        f"rate {my_rate:.2f} USD/h from {_rate_from}: "
        f"F = ${my_cost['fixed_run_usd']:.2f}, c = ${my_cost['marginal_compute_usd']:.4f}"
    )
    for _n, _usd in my_cost["projected_compute_usd_per_asset"].items():
        print(f"  N={_n:<5} ${_usd:.4f} per card, ${_usd * int(_n):,.2f} for the run")
    return


@app.cell
def _(mo):
    mo.md(r"""
    > ⚠️ **Remove all running resources after the lesson to prevent bills.** Stop or delete every Endpoint, Job and DevLab you started, even after a failed run, and delete bucket data you no longer need. An Endpoint or DevLab keeps billing while it runs, even when idle.
    """)
    return


if __name__ == "__main__":
    app.run()
