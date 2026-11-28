# Typhoon warnings and LLM ordering agents

Code and data for the paper *How LLM Ordering Agents Respond to Imperfect Typhoon Warnings in a Multi-Echelon Supply Chain*.

The simulator is a four-echelon beer-game supply chain (retailer, wholesaler, importer, factory) with an import port between the factory and the importer. A typhoon may suspend the port for three days. Each company is run either by an LLM agent or by a benchmark ordering policy, and all four companies receive the same typhoon warnings.

## Install

```bash
pip install -r requirements.txt
```

The results in the paper were produced with Python 3.13 and the package versions pinned in `requirements.txt`.

## What is in this repository

| Path | Content |
| --- | --- |
| `config.yaml` | All settings of the experiment (demand, delays, costs, typhoon, warnings, LLM models) |
| `sim/core.py` | Supply chain, port and warning simulator |
| `sim/policies.py` | Benchmark policies (order-up-to, human-like heuristic of Sterman 1989, warning buffer Δ = k·p·D·μ) |
| `sim/llm_agent.py` | Prompt, API clients and response cache of the LLM agents |
| `sim/bench.py`, `sim/metrics.py` | Grid runs, value of the warning system, bootstrap intervals |
| `build_reference.py` | Reference data for the port (`docs/port_reference_data.md`) |
| `run_benchmarks.py` | Benchmark runs (Sections V-A–V-C of the paper) |
| `analyze_benchmark_paths.py` | Holding and backlog by echelon on single scenarios (Section V-B) |
| `run_sensitivity.py` | Benchmark results under other settings (Section V-D, `docs/sensitivity.md`) |
| `make_figure1.py`, `make_figure2.py` | Fig. 1 and Fig. 2 |
| `run_llm.py` | LLM experiment (Section VI) |
| `analyze_llm.py` | Tables V–VIII of Section VI from the LLM runs |
| `analyze_llm_extra.py` | Further numbers of Section VI (Table IV, parts of the value, cost by echelon, order timing, buffers with the same reaction index and the paths on which each chain does worse than them, bullwhip ratios, reasons) |
| `data/` | Daily port calls (IMF PortWatch) and storm–port pairs (IBTrACS), 2019–2025. Ports are identified by their PortWatch IDs |
| `docs/parameters.md` | Full parameter set and the target stocks of the order-up-to policy |
| `docs/port_reference_data.md` | Full method and results of the reference data for the port |
| `docs/sensitivity.md` | Benchmark results under other settings |
| `results/` | All outputs used in the paper |

## Reproduce the results

### Reference data for the port

```bash
python build_reference.py
```

Output goes to `results/port_reference_data/` and `data/global_closure_cases.csv`.

### Benchmarks (Section V)

```bash
python run_benchmarks.py           # about 10 minutes on 2 cores
python analyze_benchmark_paths.py
python run_sensitivity.py          # about 30 minutes on 2 cores
python make_figure1.py
```

`run_benchmarks.py` runs the order-up-to policy and the human-like heuristic on 1,000 demand paths and on the 10 demand paths of the LLM experiment. `python run_benchmarks.py --quick` runs a short check on 150 paths. The warning buffer of both policies follows the probability in the warning, is held at its last size from the day on which a suspension is announced (day 16) until the port reopens, and is removed when the port reopens or when the typhoon passes without a suspension.

### LLM experiment (Section VI)

The four models are Claude Sonnet 5.5 (`claude-sonnet-5-5`) and Claude Opus 5.5 (`claude-opus-5-5`) from Anthropic and GPT-6.1 Terra (`gpt-6.1-terra`) and GPT-6.2 Sol (`gpt-6.2-sol`) from OpenAI. They were called through the providers' APIs in November 2026, at the provider's default sampling (no temperature sent) and with the reasoning effort set to low (`effort: "low"` in `config.yaml`). With this setting, Opus and Terra used on average 146 and 51 reasoning tokens per reply, and Sonnet and Sol replied without reasoning tokens.

All responses, with their prompts and token use, are stored in `results/llm/calls.jsonl.gz`. To re-analyse the runs without calling any API:

```bash
python analyze_llm.py
python analyze_llm_extra.py
python make_figure2.py
```

To run the experiment again, set the API keys as environment variables (never in a file) and run:

```bash
export ANTHROPIC_API_KEY=...
export OPENAI_API_KEY=...
gunzip -k results/llm/calls.jsonl.gz   # optional: reuse the stored responses as a cache
python run_llm.py --dry-run            # number of calls only, no API use
python run_llm.py                      # the four models of the paper
python analyze_llm.py
python analyze_llm_extra.py
```

With the stored responses unzipped, `run_llm.py` reuses every stored answer and makes no new calls. Without them, it makes 6,640 calls per model, 26,560 in all. Without prefix sharing, a model would face 960 decisions per demand path (6 scenarios × 40 days × 4 echelons); with it, it needs 664 calls. All six scenarios share days 0 to 10, the two NONE scenarios also share days 11 to 15, the four WARN scenarios share days 11 to 14, and the two WARN scenarios with the same update share day 15. Each reply may use at most 2,000 output tokens including reasoning, and API errors are retried up to 8 times. `calls.jsonl.gz` also contains 225 pilot calls of Claude Sonnet 5.5 with an earlier prompt. Their cache keys differ from those of the final prompt, so they are not used in the paper.

## Outputs and the paper

| File | Paper |
| --- | --- |
| `results/benchmarks/validation_bullwhip.csv` | Section V-A |
| `results/benchmarks/reaction_sweep.csv`, `reaction_sweep_llmpaths.csv` | Fig. 1, Table III, Section V-B |
| `results/benchmarks/path_breakdown.csv` | Section V-B (cost by echelon on single scenarios) |
| `results/benchmarks/sensitivity_main.csv` | Section V-D, `docs/sensitivity.md` |
| `results/benchmarks/sensitivity.csv` | Both policies at k ≤ 1 under some of the same settings (not reported in the paper) |
| `results/benchmarks/tuned_targets.json` | Target stocks of the order-up-to policy (Section IV-A) |
| `results/llm/extra_table4.csv` | Table IV and the parts of the value of the warning (Section VI-C) |
| `results/llm/rq1_reaction.csv` | Table V |
| `results/llm/rq2_updating.csv` | Table VI |
| `results/llm/rq3_value.csv`, `tests.csv` | Table VII |
| `results/llm/regression.csv` | Table VIII |
| `results/llm/extra_reasons.csv` | Reasons named in Section VI-A |
| `results/llm/extra_breakdown_toward_suspend.csv`, `extra_timing.csv`, `extra_matched.csv`, `extra_matched_paired.csv`, `extra_bullwhip_toward_suspend.csv` | Sections VI-C and VI-D, Fig. 2 |
| `results/port_reference_data/` | `docs/port_reference_data.md` |

## Data sources

- IMF PortWatch, daily port calls from satellite AIS data.
- IBTrACS, International Best Track Archive for Climate Stewardship (NOAA NCEI).

Both are public data sets. Please cite them when you use the files in `data/`.

## License

The code is released under the MIT License (see `LICENSE`).
