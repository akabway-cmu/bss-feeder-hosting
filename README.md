# How many swap stations can a feeder host?

In an earlier paper I sized one electric motorcycle battery swap station in Kampala and scheduled its charging with a MILP ([Rurangwa, Ahereza and Thornburg, IEEE ENERGYCON 2026](#reference)). Sizing for reliability gave 8 charger bays. Sizing for cost gave 22.

One station is small. It draws about 10 kW in the evening, which a distribution feeder barely notices. But the same paper projects about 18,900 stations in Greater Kampala by 2033. At the evening load in this model, that is roughly 175 MW of uncontrolled charging at 20:00, against a national evening peak of about 630 MW. So the grid question is not about one station. It is about how many stations a feeder can take before it runs out of room, and whether the 8 or 22 bay design changes that number.

## What I did

1. Rebuilt the swap demand from figures published in the paper (54 swaps a day, 34.3% of them between 17:00 and 21:59, arrival charge with mean 27.5% and standard deviation 19.8%).
2. Rebuilt the station MILP in Pyomo with the open HiGHS solver, and checked it against Table I of the paper.
3. Put stations on the IEEE 33-bus feeder in pandapower, with the feeder's load following Uganda's daily load curve.
4. Added stations one at a time, either all at the weak far end (bus 17) or spread along the feeder, until a bus dropped below 0.95 pu. A number counts as hosted if the limit holds in at least 95% of 200 random draws.

## Result

![Stations hosted](results/hosting_capacity.png)

| Charging | All at the far end | Spread along the feeder |
|---|---|---|
| Uncontrolled | 6 | 25 |
| Smart, 8 bays | 21 | 77 |
| Smart, 22 bays | 14 | 50 |

Smart charging with 8 bays lets the feeder host about three times as many stations as uncontrolled charging. The 22 bay design, which is the cheapest in the paper (about 45% saving against about 20% for 8 bays), hosts about a third fewer stations than 8 bays.

The reason is in the figure below. With 22 bays the scheduler moves almost all charging into the cheap night hours and runs many bays at once, so each station peaks at about 24 kW in the early hours of the morning. With many stations, that new night peak becomes the limit. With 8 bays the charging is spread more evenly and the station never draws more than 8.8 kW.

![Station load by hour](results/station_load_by_hour.png)

So the design that is best for the station owner's bill is not the best for the feeder. A 22 bay station with a cap on its total power may get most of the saving without the night peak. I have not tested that yet.

## Check against the paper

| Bays | This repo (feasible, saving) | Paper Table I |
|---|---|---|
| 8 | 100%, 20.0% | 96%, 17.5% |
| 22 | 100%, 44.7% | 100%, 43.7% |

The 8 bay saving falls inside the paper's 90% confidence interval (11.8% to 24.8%). The differences come from the rebuilt hourly demand, a normal distribution for arrival charge, and leaving out the small health term in the objective.

## Limits

- Voltage is the only limit. The IEEE 33-bus case has no cable ratings, so a cable or transformer could reach its limit first.
- "Spread" puts the same share of load on every bus. Real stations sit at particular places.
- Only the Q1 tariff and emission factors are used. In Q4, night power is not all hydro, so the smart schedules could change.
- The hourly pattern of swaps is rebuilt from published summaries, not from station records. Compared with the station data used in the paper, about 10% of swaps land in a different hour.
- The feeder is a standard test case, not a Ugandan feeder. The substation is held at 1.03 pu and chargers are assumed to run at 0.98 power factor.

## Run it

```
python -m venv .venv
source .venv/Scripts/activate   # on Linux or Mac: source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

It takes a few minutes and writes everything to `results/`.

## Data

All inputs are public and listed with sources in [data/sources.md](data/sources.md). No raw swap records are used or stored here.

## Reference

A. Rurangwa, I. Ahereza and J. Thornburg, "Smart Charging and Power Infrastructure Sizing for Electric Motorcycle Battery Swap Stations," IEEE International Energy Conference (ENERGYCON), Paris, 2026 (accepted).
