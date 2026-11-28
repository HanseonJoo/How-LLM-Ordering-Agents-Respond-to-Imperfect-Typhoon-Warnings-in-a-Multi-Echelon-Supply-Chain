# Benchmark summary (1000 demand paths per cell)

Tuned order-up-to levels: [20.0, 20.0, 20.0, 14.0]

## base_stock, scope=port
|    k |   V_WARN |   V_WARN_lo |   V_WARN_hi |   V_WARN_pct |   gain_suspend_WARN |   loss_open_WARN |
|-----:|---------:|------------:|------------:|-------------:|--------------------:|-----------------:|
| 0    |     0    |        0    |        0    |         0    |                0    |             0    |
| 0.25 |     5.11 |        4.1  |        6.09 |         0.78 |                5.69 |             0.58 |
| 0.5  |     6.35 |        4.62 |        8.06 |         0.97 |                8.49 |             2.14 |
| 0.75 |     3.86 |        1.62 |        6.08 |         0.59 |                8.51 |             4.65 |
| 1    |    -0.85 |       -3.38 |        1.69 |        -0.13 |                6.98 |             7.83 |
| 1.25 |    -7.85 |      -10.49 |       -5.18 |        -1.2  |                3.75 |            11.6  |
| 1.5  |   -15.8  |      -18.52 |      -13    |        -2.42 |               -0.04 |            15.76 |
| 2    |   -32.28 |      -35.12 |      -29.33 |        -4.95 |               -7.53 |            24.75 |
| 3    |   -68.49 |      -71.52 |      -65.4  |       -10.51 |              -23.37 |            45.12 |
| 4    |  -110.92 |     -114.28 |     -107.53 |       -17.02 |              -41.42 |            69.5  |

## base_stock, scope=all
|    k |   V_WARN |   V_WARN_lo |   V_WARN_hi |   V_WARN_pct |   gain_suspend_WARN |   loss_open_WARN |
|-----:|---------:|------------:|------------:|-------------:|--------------------:|-----------------:|
| 0    |     0    |        0    |        0    |         0    |                0    |             0    |
| 0.25 |    -2.03 |       -3.65 |       -0.4  |        -0.31 |                1.21 |             3.24 |
| 0.5  |   -13.51 |      -16.26 |      -10.75 |        -2.07 |               -2.96 |            10.55 |
| 0.75 |   -35.24 |      -38.99 |      -31.56 |        -5.41 |              -13.66 |            21.58 |
| 1    |   -62.78 |      -67.29 |      -58.28 |        -9.64 |              -28.1  |            34.68 |
| 1.25 |  -101.6  |     -106.82 |      -96.35 |       -15.59 |              -51.42 |            50.18 |
| 1.5  |  -145.39 |     -151.34 |     -139.51 |       -22.31 |              -78.86 |            66.54 |
| 2    |  -246.68 |     -254.09 |     -239.44 |       -37.86 |             -140.99 |           105.7  |
| 3    |  -499.26 |     -508.5  |     -490.04 |       -76.62 |             -295.42 |           203.83 |
| 4    |  -787.64 |     -798.07 |     -777.39 |      -120.88 |             -466.71 |           320.93 |

## sterman, scope=port
|    k |   V_WARN |   V_WARN_lo |   V_WARN_hi |   V_WARN_pct |   gain_suspend_WARN |   loss_open_WARN |
|-----:|---------:|------------:|------------:|-------------:|--------------------:|-----------------:|
| 0    |     0    |        0    |        0    |         0    |                0    |             0    |
| 0.25 |     3.23 |        1.94 |        4.75 |         0.24 |                3.37 |             0.14 |
| 0.5  |     4.77 |        2.75 |        7.01 |         0.35 |                5.81 |             1.05 |
| 0.75 |     6.06 |        3.36 |        9.18 |         0.45 |                8.1  |             2.04 |
| 1    |     7.27 |        3.68 |       11.17 |         0.54 |               10.14 |             2.87 |
| 1.25 |     7.18 |        2.85 |       12.04 |         0.53 |               11.66 |             4.48 |
| 1.5  |     6.57 |        1.48 |       12.32 |         0.49 |               12.65 |             6.08 |
| 2    |     2.62 |       -4.12 |        9.85 |         0.19 |               12.85 |            10.24 |
| 3    |   -14.01 |      -23.78 |       -3.84 |        -1.04 |                8.14 |            22.15 |
| 4    |   -45.12 |      -57.39 |      -32.37 |        -3.33 |               -5.37 |            39.75 |

## sterman, scope=all
|    k |   V_WARN |   V_WARN_lo |   V_WARN_hi |   V_WARN_pct |   gain_suspend_WARN |   loss_open_WARN |
|-----:|---------:|------------:|------------:|-------------:|--------------------:|-----------------:|
| 0    |     0    |        0    |        0    |         0    |                0    |             0    |
| 0.25 |   -24.94 |      -28.15 |      -21.56 |        -1.84 |              -17.36 |             7.58 |
| 0.5  |   -58.45 |      -64.02 |      -52.83 |        -4.32 |              -39.37 |            19.08 |
| 0.75 |  -101.52 |     -108.89 |      -93.9  |        -7.5  |              -67.58 |            33.94 |
| 1    |  -150.07 |     -159.43 |     -140.67 |       -11.09 |              -99.25 |            50.82 |
| 1.25 |  -205.48 |     -216.47 |     -194.04 |       -15.19 |             -134.73 |            70.75 |
| 1.5  |  -262.91 |     -275.34 |     -250.12 |       -19.43 |             -170.78 |            92.14 |
| 2    |  -393.56 |     -409.15 |     -377.56 |       -29.09 |             -251.83 |           141.73 |
| 3    |  -690.77 |     -711.7  |     -669.49 |       -51.05 |             -435.72 |           255.05 |
| 4    | -1048.92 |    -1075.47 |    -1021.57 |       -77.52 |             -663.1  |           385.83 |

## Validation (no typhoon): bullwhip ratios
| family     |   bw_e0 |   bw_e1 |   bw_e2 |   bw_e3 |   amplifies |
|:-----------|--------:|--------:|--------:|--------:|------------:|
| base_stock |    1.06 |    1.11 |    1.16 |    1.19 |        0.83 |
| sterman    |    0.75 |    1.32 |    2.48 |    3.76 |        0.98 |

## Sensitivity
| tag                                     | family     |    k |   V_WARN |   V_WARN_lo |   V_WARN_hi |   C_NONE_OPEN |   C_NONE_SUSPEND |
|:----------------------------------------|:-----------|-----:|---------:|------------:|------------:|--------------:|-----------------:|
| sens:congestion_cap=congestion_cap=4.5  | base_stock | 0.25 |     8.12 |        6.94 |        9.32 |        593.83 |           780.72 |
| sens:congestion_cap=congestion_cap=4.5  | base_stock | 0.5  |    11.57 |        9.53 |       13.67 |        593.83 |           780.72 |
| sens:congestion_cap=congestion_cap=4.5  | base_stock | 0.75 |    10.73 |        8.03 |       13.54 |        593.83 |           780.72 |
| sens:congestion_cap=congestion_cap=4.5  | base_stock | 1    |     7.01 |        3.95 |       10.36 |        593.83 |           780.72 |
| sens:congestion_cap=congestion_cap=4.5  | sterman    | 0.25 |     3.9  |        2.47 |        5.51 |       1336.2  |          1401.4  |
| sens:congestion_cap=congestion_cap=4.5  | sterman    | 0.5  |     6.38 |        4.22 |        8.71 |       1336.2  |          1401.4  |
| sens:congestion_cap=congestion_cap=4.5  | sterman    | 0.75 |     8.79 |        5.9  |       12.1  |       1336.2  |          1401.4  |
| sens:congestion_cap=congestion_cap=4.5  | sterman    | 1    |    11.13 |        7.39 |       15.22 |       1336.2  |          1401.4  |
| sens:congestion_cap=congestion_cap=6    | base_stock | 0.25 |     1.95 |        1.3  |        2.58 |        593.83 |           651.23 |
| sens:congestion_cap=congestion_cap=6    | base_stock | 0.5  |     0.91 |       -0.22 |        2.07 |        593.83 |           651.23 |
| sens:congestion_cap=congestion_cap=6    | base_stock | 0.75 |    -2.89 |       -4.38 |       -1.39 |        593.83 |           651.23 |
| sens:congestion_cap=congestion_cap=6    | base_stock | 1    |    -8.48 |      -10.22 |       -6.77 |        593.83 |           651.23 |
| sens:congestion_cap=congestion_cap=6    | sterman    | 0.25 |     1.44 |        0.37 |        2.62 |       1336.2  |          1342.42 |
| sens:congestion_cap=congestion_cap=6    | sterman    | 0.5  |     1.26 |       -0.53 |        3.17 |       1336.2  |          1342.42 |
| sens:congestion_cap=congestion_cap=6    | sterman    | 0.75 |     1.11 |       -1.48 |        3.81 |       1336.2  |          1342.42 |
| sens:congestion_cap=congestion_cap=6    | sterman    | 1    |     0.05 |       -3.24 |        3.52 |       1336.2  |          1342.42 |
| sens:global_draws=                      | base_stock | 0.25 |     2.09 |        1.26 |        2.94 |        593.83 |           660.08 |
| sens:global_draws=                      | base_stock | 0.5  |     1.09 |       -0.39 |        2.55 |        593.83 |           660.08 |
| sens:global_draws=                      | base_stock | 0.75 |    -2.58 |       -4.52 |       -0.58 |        593.83 |           660.08 |
| sens:global_draws=                      | base_stock | 1    |    -8.17 |      -10.41 |       -5.87 |        593.83 |           660.08 |
| sens:global_draws=                      | sterman    | 0.25 |     1.18 |        0.12 |        2.34 |       1336.2  |          1344.04 |
| sens:global_draws=                      | sterman    | 0.5  |     1.59 |       -0.21 |        3.59 |       1336.2  |          1344.04 |
| sens:global_draws=                      | sterman    | 0.75 |     0.81 |       -1.66 |        3.39 |       1336.2  |          1344.04 |
| sens:global_draws=                      | sterman    | 1    |    -0.25 |       -3.4  |        3.08 |       1336.2  |          1344.04 |
| sens:probabilities=p_high=0.7,p_low=0.3 | base_stock | 0.25 |     5.11 |        4.1  |        6.09 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.7,p_low=0.3 | base_stock | 0.5  |     6.35 |        4.62 |        8.06 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.7,p_low=0.3 | base_stock | 0.75 |     3.86 |        1.62 |        6.08 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.7,p_low=0.3 | base_stock | 1    |    -0.85 |       -3.38 |        1.69 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.7,p_low=0.3 | sterman    | 0.25 |     3.23 |        1.94 |        4.75 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.7,p_low=0.3 | sterman    | 0.5  |     4.77 |        2.75 |        7.01 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.7,p_low=0.3 | sterman    | 0.75 |     6.06 |        3.36 |        9.18 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.7,p_low=0.3 | sterman    | 1    |     7.27 |        3.68 |       11.17 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.8,p_low=0.2 | base_stock | 0.25 |     5.09 |        4.08 |        6.08 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.8,p_low=0.2 | base_stock | 0.5  |     5.65 |        3.9  |        7.34 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.8,p_low=0.2 | base_stock | 0.75 |     3.02 |        0.82 |        5.23 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.8,p_low=0.2 | base_stock | 1    |    -2.99 |       -5.47 |       -0.49 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.8,p_low=0.2 | sterman    | 0.25 |     3.32 |        2.02 |        4.84 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.8,p_low=0.2 | sterman    | 0.5  |     4.86 |        2.87 |        7.1  |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.8,p_low=0.2 | sterman    | 0.75 |     6.1  |        3.43 |        9.18 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.8,p_low=0.2 | sterman    | 1    |     7.16 |        3.55 |       11.09 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.9,p_low=0.1 | base_stock | 0.25 |     4.53 |        3.53 |        5.51 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.9,p_low=0.1 | base_stock | 0.5  |     5.57 |        3.84 |        7.26 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.9,p_low=0.1 | base_stock | 0.75 |     1.7  |       -0.45 |        3.84 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.9,p_low=0.1 | base_stock | 1    |    -4.61 |       -7.05 |       -2.11 |        593.83 |           709.3  |
| sens:probabilities=p_high=0.9,p_low=0.1 | sterman    | 0.25 |     3.35 |        2.02 |        4.89 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.9,p_low=0.1 | sterman    | 0.5  |     5.03 |        2.95 |        7.23 |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.9,p_low=0.1 | sterman    | 0.75 |     6.06 |        3.31 |        9.2  |       1336.2  |          1370.05 |
| sens:probabilities=p_high=0.9,p_low=0.1 | sterman    | 1    |     6.79 |        3.23 |       10.81 |       1336.2  |          1370.05 |