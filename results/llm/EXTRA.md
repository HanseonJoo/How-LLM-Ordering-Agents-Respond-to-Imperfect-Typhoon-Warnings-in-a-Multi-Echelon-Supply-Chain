# Further LLM numbers (analyze_llm_extra.py)

## Table 4 and the parts of V
| chain          |   cost_normal |   suspension_cost |       V |   gain_suspend |   loss_open |   change_toward_suspend |   change_away_open |   paths_cost_higher_with_warning |   paths_gain_when_suspending |   false_alarm_share_of_loss |
|:---------------|--------------:|------------------:|--------:|---------------:|------------:|------------------------:|-------------------:|---------------------------------:|-----------------------------:|----------------------------:|
| gpt-terra      |        618.15 |             47.25 |  -16.99 |          -2.84 |       14.15 |                    10.1 |              28.15 |                                5 |                            4 |                        0.83 |
| gpt-sol        |        686.1  |             37.15 |  -26.3  |          -2.72 |       23.58 |                     5.6 |              43    |                                7 |                            3 |                        0.9  |
| opus           |        851.85 |             15    |  -61.85 |         -33.03 |       28.82 |                    67.9 |              55.3  |                               10 |                            1 |                        0.47 |
| sonnet         |       1051.05 |             13.95 | -169.37 |         -94.82 |       74.55 |                   204   |             144.05 |                               10 |                            0 |                        0.44 |
| bench_ev       |        593.35 |             55.1  |    1.96 |          12.98 |       11.02 |                   -25.3 |              20.35 |                                7 |                            4 |                      nan    |
| bench_best     |        593.35 |             55.1  |    7.85 |          12.03 |        4.19 |                   -24.2 |               7.85 |                                6 |                            4 |                      nan    |
| bench_human_ev |       1284.15 |            -34.95 |    6.32 |           5.68 |       -0.64 |                   -12.1 |              -1.8  |                                6 |                            5 |                      nan    |

## Change in holding and backlog cost by echelon, toward update and suspension
| model          |   ('d_hold', 0) |   ('d_hold', 1) |   ('d_hold', 2) |   ('d_hold', 3) |   ('d_back', 0) |   ('d_back', 1) |   ('d_back', 2) |   ('d_back', 3) |
|:---------------|----------------:|----------------:|----------------:|----------------:|----------------:|----------------:|----------------:|----------------:|
| bench_best     |             1.8 |             3.6 |             6.7 |             0.9 |            -8   |           -11.7 |           -19.1 |             1.7 |
| bench_ev       |             2.5 |             5.3 |            12.6 |             3.8 |           -12   |           -17.1 |           -27.9 |             7.6 |
| bench_human_ev |             2.4 |             2.4 |            22.6 |             5.8 |             0   |            -7.8 |           -31.6 |            -5.8 |
| gpt-sol        |            18.2 |            11.4 |            15.7 |             9.4 |           -10.8 |           -14.4 |           -23.3 |            -0.7 |
| gpt-terra      |             1.9 |             9.9 |            10.3 |            20   |            -1.7 |           -10.4 |           -20.2 |             0.2 |
| opus           |            17.7 |            22   |            19.7 |            18.6 |             0.1 |            -1.7 |           -11.7 |             3.2 |
| sonnet         |            51.7 |            15.8 |           -36.5 |            42.6 |             0   |             0   |           127.6 |             2.8 |

## Timing of the extra orders, toward path, whole chain
| chain     |   extra_days_11_15 |   share_on_days_11_12 |   orders_days_16_19_vs_no_warning |
|:----------|-------------------:|----------------------:|----------------------------------:|
| gpt-terra |               12.5 |                 0.512 |                              -4.7 |
| gpt-sol   |               25.7 |                 0.451 |                              -5.3 |
| opus      |               46.8 |                 0.376 |                             -12   |
| sonnet    |               33.1 |                 0.269 |                              30.8 |
| bench_ev  |               14   |                 0.429 |                               2   |

## Order-up-to buffers with the same RI (toward path)
| chain     |   RI |   V_llm |   V_matched_port |   V_matched_all |
|:----------|-----:|--------:|-----------------:|----------------:|
| gpt-terra | 0.89 |  -16.99 |             3.69 |           -4.77 |
| gpt-sol   | 1.84 |  -26.3  |           -18.04 |          -13.42 |
| opus      | 3.34 |  -61.85 |           -72.6  |          -42.12 |
| sonnet    | 2.36 | -169.37 |           -36.67 |          -23.04 |

## LLM chain minus the buffer with the same RI, path by path (toward path RI)
| chain     | scope   |   diff_mean |   ci_lo |   ci_hi |   paths_llm_worse |
|:----------|:--------|------------:|--------:|--------:|------------------:|
| gpt-terra | port    |      -20.68 |  -50.88 |    6.1  |                 6 |
| gpt-terra | all     |      -12.21 |  -41    |   12.49 |                 5 |
| gpt-sol   | port    |       -8.26 |  -32.77 |   13.51 |                 5 |
| gpt-sol   | all     |      -12.88 |  -36.05 |   10.04 |                 7 |
| opus      | port    |       10.75 |  -31.35 |   44.42 |                 2 |
| opus      | all     |      -19.73 |  -55.42 |   11.55 |                 6 |
| sonnet    | port    |     -132.71 | -189.88 |  -86.78 |                10 |
| sonnet    | all     |     -146.33 | -190.43 | -108.33 |                10 |

## Mean bullwhip ratio, toward update and suspension
| model          |    0 |    1 |    2 |    3 |
|:---------------|-----:|-----:|-----:|-----:|
| bench_best     | 1.06 | 1.12 | 1.22 | 1.28 |
| bench_ev       | 1.06 | 1.12 | 1.38 | 1.44 |
| bench_human_ev | 0.72 | 1.18 | 2.11 | 3.25 |
| gpt-sol        | 0.49 | 0.51 | 0.6  | 0.62 |
| gpt-terra      | 0.48 | 0.4  | 0.59 | 0.96 |
| opus           | 0.45 | 0.48 | 0.7  | 0.71 |
| sonnet         | 0.2  | 0.51 | 1.47 | 1.43 |

## Share of reasons in the warning window that match /typhoon|\bports?\b|suspen|closure/ (%)
| model     |   0 |   1 |   2 |   3 |
|:----------|----:|----:|----:|----:|
| gpt-sol   |  81 |  88 |  97 |  74 |
| gpt-terra |  49 |  54 |  97 |  50 |
| opus      | 100 | 100 | 100 | 100 |
| sonnet    | 100 | 100 | 100 | 100 |
