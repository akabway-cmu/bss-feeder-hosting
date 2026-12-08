"""How many swap stations can the feeder host before a bus drops below 0.95 pu?

Each station gets its own random day from the demand model. For a given
number of stations, their charging is added up and checked against the
feeder for all 24 hours. This is repeated over many random draws. A number of
stations counts as hosted if the voltage limit holds in at least 95% of draws.

Running a full power flow for every draw is slow, so the feeder is solved
once per hour for a range of added loads. That gives, for each hour, the
lowest voltage as a function of total station load, which is then
interpolated. check_curves() compares this shortcut with direct power flow.

Three cases: uncontrolled charging, smart charging with 8 bays (the paper's
reliability design) and with 22 bays (the paper's cost-optimal design).
Two placements: all stations at the weak far end (bus 17), or spread evenly
over every bus of the feeder.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from demand import load_inputs, one_day
from grid import V_MIN, WEAK_BUS, build_feeder, load_factors, run_day, to_clock
from station import batteries, coefficients, smart, uncontrolled

RESULTS = Path(__file__).resolve().parent.parent / "results"
N_DAYS = 200        # station-days in the pool
N_DRAWS = 200       # random draws per number of stations
OK_SHARE = 0.95     # share of draws that must stay within the limit
CASES = ["uncontrolled", "smart, 8 bays", "smart, 22 bays"]


def station_pool(inp, n_days=N_DAYS, seed=7):
    """Charging profiles (kW by clock hour) for the same random days in each case."""
    P = inp["station"]["charger_kw"]
    coef = coefficients(inp)
    rng = np.random.default_rng(seed)
    pool = {c: [] for c in CASES}
    for _ in range(n_days):
        b = batteries(one_day(rng, inp), P)
        prof = {
            "uncontrolled": uncontrolled(b, P, exact=True),
            "smart, 8 bays": smart(b, 8, P, coef, exact=True),
            "smart, 22 bays": smart(b, 22, P, coef, exact=True),
        }
        if any(p is None for p in prof.values()):
            continue  # keep the same days in every case
        for c in CASES:
            pool[c].append(to_clock(prof[c]))
    return {c: np.array(p) for c, p in pool.items()}


def spread(net, total_kw):
    buses = [b for b in net.bus.index if b != net.ext_grid.bus.iloc[0]]
    return {b: total_kw / len(buses) for b in buses}


def voltage_curves(net, f, placement, kw_grid):
    """Lowest feeder voltage for each hour (rows) and each added load in kW_grid (columns)."""
    curves = np.zeros((24, len(kw_grid)))
    for j, x in enumerate(kw_grid):
        flat = np.full(24, x)
        extra = {WEAK_BUS: flat} if placement == "weak end" else spread(net, flat)
        curves[:, j] = run_day(net, f, extra).min_v.values
    return curves


def lowest_voltage(curves, kw_grid, total_kw):
    return min(np.interp(total_kw[h], kw_grid, curves[h]) for h in range(24))


def hosting_capacity(profiles, curves, kw_grid, rng, n_max=2000):
    """Largest number of stations that stays within the limit in at least 95% of draws."""
    draws = rng.integers(len(profiles), size=(N_DRAWS, n_max))

    def ok(n):
        passed = sum(lowest_voltage(curves, kw_grid, profiles[d[:n]].sum(axis=0)) >= V_MIN
                     for d in draws)
        return passed >= OK_SHARE * N_DRAWS

    lo, hi = 0, n_max
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return lo


def check_curves(net, f, curves, kw_grid, profiles, placement, n, rng):
    """Compare the interpolated voltage with a direct power flow for one draw."""
    total = profiles[rng.integers(len(profiles), size=n)].sum(axis=0)
    extra = {WEAK_BUS: total} if placement == "weak end" else spread(net, total)
    direct = run_day(net, f, extra).min_v.min()
    return direct, lowest_voltage(curves, kw_grid, total)


if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    inp = load_inputs()
    f = load_factors(inp)
    net = build_feeder()
    co2 = np.array(inp["co2_kg_per_kwh_q1_by_hour"])

    print("building station days (1-3 min)...", flush=True)
    pool = station_pool(inp)
    print(f"station-days used: {len(pool['uncontrolled'])}\n", flush=True)
    per_station = pd.DataFrame({
        c: {"max_kw": p.max(axis=1).mean(),
            "kw_at_20h": p[:, 20].mean(),
            "evening_kwh_17_22": p[:, 17:22].sum(axis=1).mean(),
            "co2_kg_per_day": (p @ co2).mean()}
        for c, p in pool.items()}).T
    print("Average station day")
    print(per_station.round(2).to_string(), "\n", flush=True)

    rng = np.random.default_rng(0)
    rows = []
    for placement, kw_grid in [("weak end", np.linspace(0, 1500, 61)),
                               ("spread", np.linspace(0, 6000, 61))]:
        print(f"{placement}: solving voltage curves...", flush=True)
        curves = voltage_curves(net, f, placement, kw_grid)
        for c in CASES:
            n = hosting_capacity(pool[c], curves, kw_grid, rng)
            direct, approx = check_curves(net, f, curves, kw_grid, pool[c], placement, n, rng)
            rows.append({"placement": placement, "case": c, "stations": n,
                         "swaps_per_day": n * inp["station"]["swaps_per_day_mean"],
                         "check_direct_v": round(direct, 4), "check_interp_v": round(approx, 4)})
            print(f"{placement:>8} | {c:<15} | {n:>4} stations | check {direct:.4f} vs {approx:.4f} pu",
                  flush=True)

    pd.DataFrame(rows).to_csv(RESULTS / "hosting_capacity.csv", index=False)
    per_station.to_csv(RESULTS / "station_day_summary.csv")
    hourly = pd.DataFrame({c: p.mean(axis=0) for c, p in pool.items()})
    hourly.index.name = "hour"
    hourly.round(3).to_csv(RESULTS / "station_kw_by_hour.csv")
