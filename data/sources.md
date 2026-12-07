# Data sources

Everything in `paper_inputs.json` is public. No raw swap records are used or stored in this repo.

## Station
From Rurangwa, Ahereza and Thornburg, "Smart Charging and Power Infrastructure Sizing for Electric Motorcycle Battery Swap Stations", IEEE ENERGYCON 2026 (accepted), Section III-A and III-B.

- Battery 2.16 kWh (72 V, 30 Ah LFP), charger 1.1 kW, effective charging efficiency 0.73
- 54 swaps per day on average (range 43 to 66), 34.3% of swaps between 17:00 and 21:59
- Arrival state of charge: mean 27.5%, standard deviation 19.8%. Departure: mean 99.8%
- 2.14 kWh of grid energy per swap, 115.6 kWh per day, mean charging time 1.95 h

## Tariff
ERA, Schedule of end-user tariffs for Umeme, Q1 2025, commercial time-of-use (Code 10.2).
https://www.era.go.ug/wp-content/uploads/2025/05/20250103_ScheduleEnduserTariffsQ12025.pdf

Off-peak 00:00 to 06:00 is 343.2 UGX/kWh, shoulder 06:00 to 18:00 is 577.1, peak 18:00 to 24:00 is 775.7.

## Uganda system load
Read by eye from Fig. 1 of the paper, which is adapted from ERA's Least Cost Electricity Expansion Plan 2020 to 2030. Values are within about 5 MW. Hour 1 in the figure is taken as 00:00 to 01:00.
https://www.era.go.ug/download/least-cost-electricity-expansion-plan-2020-2030/

Only the shape of this curve is used, to scale the feeder's own load over the day.

## CO2 emission factors (Q1, by hour)
Marginal factors built in the paper (Section III-C) from the seasonal generation mix in Vanatta et al., "Emissions impacts of electrifying motorcycle taxis in Kampala, Uganda", vol. 104, 103193.
https://www.sciencedirect.com/science/article/pii/S1361920922000244

In Q1, hydro covers all hours except the evening, when heavy fuel oil supplies part of the marginal generation.

## Charger cost
USD 357 per charger including installation, from Gull et al., "Design and optimization of electric vehicle battery swapping stations with integrated storage for enhanced efficiency", Journal of Energy Storage 129 (2025) 117211. Spread over 5 years with no salvage value, as in the paper.

The exchange rate of 3,689.1 UGX/USD is the one used in the paper's analysis. It gives the 721.94 UGX per charger per day reported in Section IV-B.

## Paper results used as a check
Table I of the paper: at 8 bays, 96% feasibility, 17.5% cost saving and 32.3% peak reduction. Cost-optimal size is 22 bays, with 43.7% saving and 85.7% peak reduction.
