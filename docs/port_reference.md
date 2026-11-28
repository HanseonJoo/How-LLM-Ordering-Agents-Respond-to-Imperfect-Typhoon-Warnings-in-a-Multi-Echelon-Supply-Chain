# Reference data for the port model

This note gives the full method behind the port model of the paper (Appendix C of the paper). The code is `build_reference.py`, and the data are in `data/` and `results/calibration/`. Ports are identified by their IMF PortWatch IDs.

The simulated port and typhoon are virtual. Their suspension is set from global data, namely the most common start, a three-day length, a severe case close to the 90th percentile, and the median recovery. Section 1 describes the data and the measures taken from them, Section 2 their limits, and Section 3 evidence that authorities suspend before the storm's track is certain.

## 1. Port calls around typhoons

We paired every typhoon in IBTrACS v04r01 (Knapp et al., 2010; Gahtan et al., 2024) that reached 34 kt with each port within 400 km of its track. The closest approaches of the paired storms fall between March 2019 and October 2025. Ports are those in IMF PortWatch with at least 634 recorded vessel calls, and daily port calls are PortWatch counts of vessel arrivals from satellite AIS data (Arslanalp et al., 2021; IMF, 2026). For each storm–port pair, the baseline is the median of daily calls from 35 to 8 days before the closest approach, and the disruption measure is the lowest ratio of calls to the baseline within two days of the closest approach. Each port's storm-free days, at least 14 days away from any storm, give that port's own null distribution. A pair counts as disrupted if its lowest ratio is below the port's storm-free 5th percentile and at most half of the baseline. We drop ports whose calls are too sparse to show a drop (a 5th percentile of zero) or whose storm-free false-alarm rate exceeds 6%. This leaves 136 of 337 ports in 30 countries, with 1,501 pairs from 240 storms. On their storm-free days the rule flags 4.4% of days.

What the global data measure. No port publishes suspension times worldwide, so the global analysis measures disruption indirectly, as a fall in the daily number of vessels arriving at a port, which satellite AIS records for every port. Three measures follow from each detected disruption. Its length is the number of consecutive days, around its lowest day, on which calls stay at or below the larger of half the baseline and the port's storm-free 5th percentile. Its lost traffic is the shortfall of calls below the baseline over those days, divided by the baseline, so that it is counted in days of normal traffic. Its catch-up time is the number of days after the disruption until the cumulative excess of calls over the baseline first reaches half of the lost calls, searched over 28 days. Because arrivals are counted by day and ships can skip a port altogether, these measures are coarser than port-authority records. They give a disruption's start to the day and its length in days of lost traffic. The code, the 3,425 storm–port pairs and the daily port calls are released with the simulator (this repository).

Table C1. Share of storm–port pairs with a disruption, 2019–2025.

| Group | Pairs | Disrupted |
| --- | --- | --- |
| Closest approach 0–50 km | 207 | 63% |
| 50–100 km | 192 | 61% |
| 100–150 km | 157 | 55% |
| 150–200 km | 184 | 49% |
| 200–300 km | 376 | 38% |
| 300–400 km | 385 | 30% |
| Port inside the storm's 34-kt radius | 514 | 78% |
| Port outside the 34-kt radius | 987 | 29% |
| Western North Pacific | 1,208 | 48% |
| North Atlantic | 171 | 33% |
| Eastern North Pacific | 58 | 16% |
| Indian Ocean and South Pacific | 64 | 52% |
| Ports with at least 5,000 vessel calls (54 ports) | 693 | 53% |
| All pairs | 1,501 | 46% |

Storms disrupt 46% of the ports they pass within 400 km (95% interval 39–52% over 2,000 bootstrap samples of storms), against a false-alarm rate of 4.4% on storm-free days. No bootstrap sample comes near the storm-free rate (the lowest is 33%; p < 0.001), so the detected disruptions are caused by the storms rather than by ordinary fluctuation in port calls.

Among the 683 disruptions, calls drop first on the day before the closest approach in 41% of cases, on the day itself in 24% and two days before in 22%. They stay low for a median of two calendar days (one to three between the quartiles, four at the 90th percentile), and a disruption costs a median of 1.8 days of normal traffic (0.7 to 3.9 days between the 5th and 95th percentiles). Afterwards, 71% of disruptions made up half of their lost calls within 28 days, a median of three days after the disruption ended; the rest never did, as ships skipped the port. In the simulator, a queue of D days' cargo clears in m·D days at a constant extra rate, so half of it clears in m·D/2 days. The recovery multiple is therefore m = 2 × (days to make up half of the lost calls) / (days disrupted). Its 5th, 15th, 25th, …, 95th percentiles over the 488 disruptions that made up half are 1.0, 1.3, 2.0, 2.9, 4.0, 4.0, 5.3, 7.0, 10.0 and 17.8. The simulated suspension starts at 00:00 on the day before the closest approach, the most common first low day. It lasts three days, a severe case close to the 90th percentile of lost traffic (3.2 days), and it clears at m = 4, the median. The 683 cases are released with the simulator (this repository).

## 2. Limits of the global measure

Port calls count vessel arrivals, not cargo handled, and daily data cannot resolve suspensions shorter than a day or say at what hour a suspension starts. The simulator therefore starts each suspension at 00:00 of its first low day and measures its length by the traffic lost. Ports whose calls are too sparse to show a fall are dropped (Section 1), so the data describe ports with regular traffic, which are the ports on which an importer's supply depends.

## 3. Precautionary suspensions

Suspensions without a direct hit. Yangshan halted for Hinnamnor (2022) before the storm turned north-northeast (Bloomberg News, 2022; Gahtan et al., 2024). Shanghai and Ningbo suspended container operations for Chanthu (2021), which made no landfall at Shanghai (Bloomberg News, 2021).
