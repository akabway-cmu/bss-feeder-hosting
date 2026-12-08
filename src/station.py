"""Smart charging at one swap station, following the paper's MILP.

Day runs 06:00 to 05:59, as in the paper, so overnight charging is not split.
Two ways to count energy:
  exact=False  each battery charges for whole hours at full power, as in the paper
  exact=True   same schedule, but the last hour only draws the energy still needed,
               so the energy delivered matches what the battery needs
"""

import numpy as np
from pyomo.contrib.solver.common.util import NoFeasibleSolutionError
from pyomo.environ import (Binary, ConcreteModel, ConstraintList, Objective, Set,
                           SolverFactory, Var, minimize, value)

from demand import load_inputs, one_day

START = 6
SLOTS = range(24)
SOLVER = SolverFactory("highs")


def clock(s):
    return (s + START) % 24


def slot(h):
    return (h - START) % 24


def coefficients(inp):
    """Tariff, CO2 and peak penalty for each slot of the 06:00 day."""
    t = inp["tariff_ugx_per_kwh"]
    load = np.array(inp["uganda_load_mw_by_hour"]["average"], dtype=float)
    pen = (load - load.min()) / (load.max() - load.min())
    co2 = inp["co2_kg_per_kwh_q1_by_hour"]

    tariff, ef, peak = [], [], []
    for s in SLOTS:
        h = clock(s)
        if h < 6:
            tariff.append(t["offpeak_00_to_06"])
        elif h < 18:
            tariff.append(t["shoulder_06_to_18"])
        else:
            tariff.append(t["peak_18_to_24"])
        ef.append(co2[h])
        peak.append(pen[h])
    return np.array(tariff), np.array(ef), np.array(peak)


def batteries(swaps, P):
    """Turn swaps into batteries with arrival slot, energy and hours needed."""
    out = []
    for h, kwh in swaps:
        a = slot(h)
        n = max(int(np.ceil(kwh / P)), 1)
        n = min(n, 24 - a)  # must finish before the day ends
        out.append({"arr": a, "kwh": min(kwh, n * P), "n": n})
    return out


def uncontrolled(batts, P, exact):
    """Each battery charges at full power from the hour it arrives."""
    kw = np.zeros(24)
    for b in batts:
        left = b["kwh"] if exact else b["n"] * P
        s = b["arr"]
        while left > 1e-9 and s < 24:
            kw[s] += min(P, left)
            left -= min(P, left)
            s += 1
    return kw


def smart(batts, K, P, coef, exact):
    """Paper's MILP. Returns charging power per slot, or None if K bays cannot serve the day.

    The MILP picks whole hours for each battery, as in the paper. With exact=True,
    the last chosen hour then only draws the energy that is left, so the total
    matches what the batteries need. Keeping the MILP itself in whole hours makes
    it solve in well under a second.
    """
    tariff, ef, peak = coef
    w = tariff / 1000 + ef * 100 + peak  # paper weights, health term left out

    m = ConcreteModel()
    m.B = Set(initialize=range(len(batts)))
    m.S = Set(initialize=SLOTS)
    m.x = Var(m.B, m.S, domain=Binary)  # bay in use by battery i in slot s
    m.c = ConstraintList()
    for i, b in enumerate(batts):
        m.c.add(sum(m.x[i, s] for s in SLOTS) >= b["n"])
        for s in range(b["arr"]):
            m.c.add(m.x[i, s] == 0)
    for s in SLOTS:
        m.c.add(sum(m.x[i, s] for i in m.B) <= K)
    m.obj = Objective(expr=sum(w[s] * P * m.x[i, s] for i in m.B for s in SLOTS), sense=minimize)

    try:
        SOLVER.solve(m)
    except NoFeasibleSolutionError:
        return None  # not enough bays to charge every battery in time

    kw = np.zeros(24)
    for i, b in enumerate(batts):
        chosen = [s for s in SLOTS if value(m.x[i, s]) > 0.5]
        left = b["kwh"] if exact else len(chosen) * P
        for s in chosen:
            kw[s] += min(P, left)
            left -= min(P, left)
    return kw


def evaluate(K, n_days=50, seed=42, exact=False, demand_mult=1.0, inp=None):
    """Monte Carlo over random days, as in Algorithm 1 of the paper."""
    inp = inp or load_inputs()
    P = inp["station"]["charger_kw"]
    coef = coefficients(inp)
    tariff, _, peak = coef
    rng = np.random.default_rng(seed)

    feasible, saving, peak_red, max_kw = 0, [], [], []
    for _ in range(n_days):
        batts = batteries(one_day(rng, inp, demand_mult), P)
        base = uncontrolled(batts, P, exact)
        opt = smart(batts, K, P, coef, exact)
        if opt is None:
            continue
        feasible += 1
        saving.append(1 - (tariff @ opt) / (tariff @ base))
        peak_red.append(1 - (peak @ opt) / (peak @ base))
        max_kw.append((base.max(), opt.max()))

    return {
        "K": K,
        "feasible_pct": 100 * feasible / n_days,
        "cost_saving_pct": 100 * np.mean(saving),
        "peak_weighted_reduction_pct": 100 * np.mean(peak_red),
        "max_kw_uncontrolled": np.mean([a for a, _ in max_kw]),
        "max_kw_smart": np.mean([b for _, b in max_kw]),
    }


if __name__ == "__main__":
    inp = load_inputs()
    paper = inp["paper_results_to_reproduce"]
    print(f"{'K':>3} {'feasible%':>10} {'saving%':>8} {'peak-wtd red%':>14} {'max kW unc':>11} {'max kW smart':>13}")
    for K in [6, 8, 14, 22]:
        r = evaluate(K, inp=inp)
        print(f"{K:>3} {r['feasible_pct']:>10.0f} {r['cost_saving_pct']:>8.1f} "
              f"{r['peak_weighted_reduction_pct']:>14.1f} {r['max_kw_uncontrolled']:>11.1f} {r['max_kw_smart']:>13.1f}")
    print(f"paper at K=8: {paper['K8_feasibility_pct']}% feasible, {paper['K8_cost_saving_pct']}% saving, "
          f"{paper['K8_peak_reduction_pct']}% peak reduction")
    print(f"paper at K=22: {paper['K22_cost_saving_pct']}% saving, {paper['K22_peak_reduction_pct']}% peak reduction")
