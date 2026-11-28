# Full parameter set

All settings are also in `config.yaml`. Table 1 of the paper gives the base parameters; this note gives the full set.

Table 1. Full parameter set.

| Group | Parameter | Value |
| --- | --- | --- |
| Chain | Echelons | Retailer, wholesaler, importer, factory (unlimited capacity) |
| Chain | Delays | Order 2 days; shipping 2 days; production 3 days |
| Chain | Initial state | 12 units on hand; 4 units in every pipeline slot |
| Chain | Costs | Holding 0.5 and backlog 1.0 per unit per day |
| Chain | Horizon | 40 days simulated; agents are told about 60 |
| Demand | Distribution | Independent uniform whole numbers from 0 to 8 per day, known to the agents |
| Typhoon | Suspension | Full suspension of vessel movements and cargo handling from 00:00 on day 17, the day before landfall (start of day 18), for three days, a severe case close to the 90th percentile of lost traffic in 683 disruptions worldwide (3.2 days) (see `docs/port_reference_data.md`); reopening on day 20 |
| Typhoon | Release after reopening | At most μ(1 + 1/m) units a day until the port queue clears, with recovery multiple m = 4, the median of 488 disruptions worldwide, which gives 5 units a day |
| Warnings | NONE | No warning; P(suspension) = 0.5; a suspension is announced on day 16 in both systems, and a decision to stay open is announced only under WARN |
| Warnings | WARN | 50% on day 11, then 70% (toward) or 30% (away) on day 15, each with probability 0.5 |
| Benchmarks | Order-up-to levels | 20, 20, 20, 14 (expected demand until an order arrives plus a small safety stock; confirmed by a grid search on the no-typhoon scenario over 400 separate paths) |
| Benchmarks | Heuristic | θ = 0.36, α_S = 0.26, β = 0.34, S′ = 17 (Sterman, 1989) |
| Benchmarks | Reaction multipliers | k ∈ {0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4}; buffer at the importer or at every echelon |
| Benchmarks | Demand paths | 1,000 per cell, and the 10 paths of the LLM experiment; bootstrap with 2,000 resamples (5,000 on the 10 paths) |
| LLM | Models | Claude Sonnet 5.5 (claude-sonnet-5-5), Claude Opus 5.5 (claude-opus-5-5), GPT-6.1 Terra (gpt-6.1-terra) and GPT-6.2 Sol (gpt-6.2-sol), called through the providers' APIs in November 2026 |
| LLM | Sampling | Provider default sampling (no temperature set); reasoning effort low; mean reasoning tokens per reply 146 (Opus), 51 (Terra), 0 (Sonnet, Sol); at most 2,000 output tokens including reasoning; JSON reply; all responses stored |
| LLM | Memory | The agent's own record of the run (days 0 to t − 1, one line a day) plus all public notices |
| LLM | Design | 4 models × 10 demand paths × 6 scenarios; 26,560 calls with prefix sharing |
| LLM | Error handling | API errors retried up to 8 times; an unparseable reply would pass the incoming order on and be logged (no reply needed this) |

## Target stocks of the order-up-to policy

This note explains why the safety stock of the order-up-to policy is small. Raising the target stock by one unit has two possible outcomes. If the demand before the order arrives turns out larger than the target stock, the extra unit is sold and prevents one unit of backlog, which saves 1.0 a day. If the demand turns out smaller, the extra unit is not sold and stays in stock, which costs 0.5 a day. The extra unit is worth adding only if the expected saving, the probability of a shortage times 1.0, is larger than the expected cost, the probability of no shortage times 0.5. Raising the target stock lowers the probability of a shortage, so the target stock should be raised only until this probability falls to one third, where 1/3 × 1.0 equals 2/3 × 0.5. At this target stock, a shortage still occurs in about one case out of three, so the target stock needs to be only a little above the expected demand, which is why the safety stock is small. Table 2 applies this rule to the retailer when its supplier always delivers on time. The probability of a shortage is the probability that the demand over the four days before the order arrives exceeds the target stock, and we compute it exactly from the uniform daily demand. Each row asks whether raising the target stock by one more unit lowers the expected cost. At 16 and 17, one more unit saves more than it costs, but at 18 it costs more than it saves, so the cheapest target stock is 18. When the upstream echelons hold enough stock never to run short, the retailer's cheapest target stock in our simulation is also 18. For the factory, whose production never runs short, the same calculation over three days gives 14, the same as the grid search. On the 400 demand paths of the no-typhoon scenario, a target stock of 18 at these three echelons makes the whole chain cost 626.1 per run, against 584.1 at 20.

Table 2. Whether to raise the retailer's target stock by one more unit, with a supplier that always delivers on time.

| Target stock | Probability of a shortage | Expected saving (× 1.0) | Expected cost (× 0.5) | Raise by one? |
| --- | --- | --- | --- | --- |
| 16 | 0.46 | 0.46 | 0.27 | Yes |
| 17 | 0.39 | 0.39 | 0.31 | Yes |
| 18 | 0.32 | 0.32 | 0.34 | No |

The grid search is in `run_benchmarks.py`, and the chosen target stocks are in `results/benchmarks/tuned_targets.json`.
