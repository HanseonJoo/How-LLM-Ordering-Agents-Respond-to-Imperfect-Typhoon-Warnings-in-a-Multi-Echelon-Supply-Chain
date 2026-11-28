# Sensitivity of the benchmark results

Table 1 gives the value of the warning system for the order-up-to chain on the 1,000 benchmark demand paths when one setting at a time differs from the base case. An importer buffer four times the expected-value size loses 65.5 to 160.3 in these settings. The table is written by `run_sensitivity.py`. The 95% intervals and the results for all multipliers are in `results/benchmarks/sensitivity_main.csv`.

Table 1. Value of the warning system for the order-up-to chain under other settings (cost units per run, 1,000 demand paths). A negative value means that the warning raises the expected cost.

| Setting | Best importer buffer | Importer, k = 1 | Importer, k = 2 | Every echelon, k = 1 |
| --- | --- | --- | --- | --- |
| Base case | 6.3 (k = 0.5) | −0.9 | −32.3 | −62.8 |
| Faster recovery (m = 2) | 1.9 (k = 0.25) | −8.5 | −41.0 | −81.4 |
| Slower recovery (m = 8) | 11.6 (k = 0.5) | 7.0 | −23.3 | −45.3 |
| Two-day suspension | 1.8 (k = 0.25) | −2.6 | −19.3 | −35.4 |
| Typhoons drawn from the 683 disruptions | 2.1 (k = 0.25) | −8.2 | −40.9 | −80.5 |
| Update 80% / 20% | 5.6 (k = 0.5) | −3.0 | −35.7 | −80.2 |
| Update 90% / 10% | 5.6 (k = 0.5) | −4.6 | −42.0 | −95.9 |
| Backlog cost doubled (2.0) | 14.2 (k = 0.5) | 6.9 | −39.2 | −88.7 |
| Shipping delay 3 days | 7.1 (k = 0.5) | 0.8 | −29.5 | −94.3 |
