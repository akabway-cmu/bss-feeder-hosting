"""IEEE 33-bus feeder with a daily load pattern, ready for swap stations.

The feeder's nominal load (3.7 MW) is taken as its load on Uganda's highest
day. Each hour it is scaled by the average Uganda load for that hour divided
by that highest value, so the evening peak is 88% of nominal.

The substation holds 1.03 pu, a common setting for regulated feeders. The
IEEE 33-bus case has no line ratings, so voltage is the limit used here.
"""

import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn

from demand import load_inputs

try:
    import numba  # noqa: F401  makes pandapower's power flow much faster
    NUMBA = True
except ImportError:
    NUMBA = False

V_SLACK = 1.03
V_MIN = 0.95          # lowest allowed bus voltage, pu
PF = 0.98             # power factor assumed for chargers
STRONG_BUS = 1        # next to the substation
WEAK_BUS = 17         # far end of the main feeder


def build_feeder(v_slack=V_SLACK):
    net = pn.case33bw()
    net.ext_grid["vm_pu"] = v_slack
    net.load["p0"] = net.load.p_mw
    net.load["q0"] = net.load.q_mvar
    return net


def load_factors(inp):
    load = inp["uganda_load_mw_by_hour"]
    return np.array(load["average"]) / max(load["maximum"])


def to_clock(kw_by_slot, start=6):
    """Station results run 06:00 to 05:59. Shift them to clock hours 0-23."""
    return np.roll(np.asarray(kw_by_slot), start)


def run_day(net, factors, extra_kw=None, pf=PF):
    """Run power flow for each hour.

    extra_kw: {bus: 24 values in kW by clock hour} for added charging load.
    Returns one row per hour.
    """
    extra_kw = extra_kw or {}
    tan_phi = np.tan(np.arccos(pf))
    rows = []
    for h in range(24):
        net.load["p_mw"] = net.load.p0 * factors[h]
        net.load["q_mvar"] = net.load.q0 * factors[h]
        added = [pp.create_load(net, bus, p_mw=kw[h] / 1000, q_mvar=kw[h] / 1000 * tan_phi)
                 for bus, kw in extra_kw.items()]
        pp.runpp(net, numba=NUMBA)
        v = net.res_bus.vm_pu
        rows.append({
            "hour": h,
            "min_v": v.min(),
            "min_v_bus": int(v.idxmin()),
            "head_mw": net.res_ext_grid.p_mw.iloc[0],
            "loss_kw": 1000 * net.res_line.pl_mw.sum(),
        })
        net.load.drop(added, inplace=True)
    return pd.DataFrame(rows).set_index("hour")


if __name__ == "__main__":
    inp = load_inputs()
    f = load_factors(inp)
    net = build_feeder()

    base = run_day(net, f)
    print("Base day, no stations")
    print(base.round(3).to_string())
    worst = base.min_v.idxmin()
    print(f"\nlowest voltage {base.min_v.min():.3f} pu at {worst:02d}:00, bus {base.loc[worst, 'min_v_bus']}")
    print(f"headroom above {V_MIN} pu: evening {base.min_v[18:22].min() - V_MIN:.3f}, "
          f"night {base.min_v[0:6].min() - V_MIN:.3f}")

    # How much does 100 kW move the voltage at each end of the feeder at 20:00?
    for bus in [STRONG_BUS, WEAK_BUS]:
        test = run_day(net, f, {bus: np.full(24, 100.0)})
        dv = base.min_v[20] - test.min_v[20]
        print(f"100 kW at bus {bus}: lowest voltage at 20:00 drops by {dv:.4f} pu")
