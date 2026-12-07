"""Swap demand for one station, built only from published numbers.

The paper does not publish swaps per hour. So the hourly pattern is built
from two things it does publish: 54 swaps a day, and 34.3% of them between
17:00 and 21:59. Inside and outside that evening window, swaps are spread in
proportion to Uganda's load above its night-time minimum, as a rough proxy
for how busy the city is at each hour.
"""

import json
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data" / "paper_inputs.json"
EVENING = range(17, 22)  # 17:00 to 21:59


def load_inputs(path=DATA):
    with open(path) as f:
        return json.load(f)


def hourly_rates(inp):
    """Expected swaps in each clock hour (0 = 00:00-01:00)."""
    st = inp["station"]
    load = np.array(inp["uganda_load_mw_by_hour"]["average"], dtype=float)
    activity = load - load.min()

    evening = np.zeros(24, dtype=bool)
    evening[list(EVENING)] = True

    share = np.zeros(24)
    share[evening] = st["evening_share_17_to_22"] * activity[evening] / activity[evening].sum()
    share[~evening] = (1 - st["evening_share_17_to_22"]) * activity[~evening] / activity[~evening].sum()
    return st["swaps_per_day_mean"] * share


def sample_soc(rng, n, inp):
    """Arrival state of charge in %, normal with the paper's mean and sd, kept in 0-95."""
    st = inp["station"]
    soc = rng.normal(st["arrival_soc_mean_pct"], st["arrival_soc_sd_pct"], n)
    return np.clip(soc, 0, 95)


def one_day(rng, inp, demand_mult=1.0):
    """One random day of swaps. Returns a list of (arrival hour, grid kWh needed)."""
    st = inp["station"]
    lam = hourly_rates(inp) * demand_mult
    swaps = []
    for h in range(24):
        n = rng.poisson(lam[h])
        for soc in sample_soc(rng, n, inp):
            kwh = st["battery_kwh"] * (100 - soc) / 100 / st["efficiency"]
            swaps.append((h, kwh))
    return swaps


if __name__ == "__main__":
    inp = load_inputs()
    lam = hourly_rates(inp)
    print("swaps per hour:", np.round(lam, 2))
    print(f"swaps per day: {lam.sum():.1f}")
    print(f"evening share 17-22: {lam[list(EVENING)].sum() / lam.sum():.3f}")

    rng = np.random.default_rng(1)
    days = [one_day(rng, inp) for _ in range(2000)]
    per_swap = np.mean([k for d in days for _, k in d])
    per_day = np.mean([sum(k for _, k in d) for d in days])
    print(f"grid kWh per swap: {per_swap:.2f} (paper 2.14)")
    print(f"grid kWh per day: {per_day:.1f} (paper 115.6)")
