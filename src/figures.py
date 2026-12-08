"""Two figures for the README, made from the files in results/."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from demand import load_inputs

RESULTS = Path(__file__).resolve().parent.parent / "results"
COLORS = {"uncontrolled": "#B2182B", "smart, 8 bays": "#2166AC", "smart, 22 bays": "#4DAF4A"}

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def hosting_figure():
    df = pd.read_csv(RESULTS / "hosting_capacity.csv")
    places = ["weak end", "spread"]
    cases = list(COLORS)
    x = np.arange(len(places))
    w = 0.26

    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    for i, c in enumerate(cases):
        n = [df[(df.placement == p) & (df.case == c)].stations.iloc[0] for p in places]
        bars = ax.bar(x + (i - 1) * w, n, w, color=COLORS[c], label=c)
        ax.bar_label(bars, fontsize=8, padding=2)
    ax.set_xticks(x, ["All at the far end (bus 17)", "Spread along the feeder"])
    ax.set_ylabel("Stations hosted")
    ax.set_title("Swap stations the 33-bus feeder can host before any bus drops below 0.95 pu",
                 fontsize=9)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "hosting_capacity.png", dpi=200)


def profile_figure():
    kw = pd.read_csv(RESULTS / "station_kw_by_hour.csv", index_col="hour")
    load = np.array(load_inputs()["uganda_load_mw_by_hour"]["average"])

    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    ax.axvspan(17, 22, color="0.92", zorder=0)
    ax.text(17.2, 0.97, "evening", transform=ax.get_xaxis_transform(), ha="left", va="top",
            fontsize=7, color="0.4")
    hours = np.arange(25)
    for c in COLORS:
        y = np.append(kw[c].values, kw[c].values[-1])  # repeat last value so 23:00-24:00 is drawn
        ax.step(hours, y, where="post", color=COLORS[c], label=c, lw=1.4)
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Average station load (kW)")
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 3))

    ax2 = ax.twinx()
    ax2.plot(np.arange(24) + 0.5, load, color="0.5", ls="--", lw=1, label="Uganda load (right)")
    ax2.set_ylabel("Uganda average load (MW)", color="0.4")
    ax2.spines["top"].set_visible(False)

    lines = ax.get_legend_handles_labels()
    lines2 = ax2.get_legend_handles_labels()
    ax.legend(lines[0] + lines2[0], lines[1] + lines2[1], frameon=False, fontsize=7,
              loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4)
    ax.set_title("When one station draws power, averaged over 196 random days", fontsize=9)
    fig.tight_layout()
    fig.savefig(RESULTS / "station_load_by_hour.png", dpi=200)


if __name__ == "__main__":
    hosting_figure()
    profile_figure()
    print("saved figures to results/")
