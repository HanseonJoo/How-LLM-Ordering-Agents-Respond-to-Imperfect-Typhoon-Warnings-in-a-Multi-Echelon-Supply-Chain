"""LLM experiment: every (model × seed × scenario) run of the 40-day chain with four LLM agents.

  python run_llm.py --dry-run                 # exact number of API calls (prefix sharing included), no API use
  python run_llm.py --models sonnet --seeds 0  # pilot: one model and demand path (664 calls)
  python run_llm.py                           # full grid; safe to stop and restart (calls are cached)
  python run_llm.py --mock                    # pipeline test with a fake over-reacting agent (no API)

Prefix sharing: scenarios are identical until their notices diverge, so an agent facing an identical prompt
(same seed, role, state, notices) reuses the recorded decision. This is common random numbers across scenarios
and cuts API calls by 31% (664 instead of 960 per model and seed: 40 days, NONE + WARN).
"""
from __future__ import annotations

import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import yaml

from sim.core import SupplyChainSim, build_scenarios, demand_path
from sim.llm_agent import LLMClient, LLMPolicy, MockLLM
from sim.policies import equilibrium_targets

ROOT = Path(__file__).parent


def load_cache(path: Path) -> dict:
    cache = {}
    if path.exists():
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:   # a line cut off when a run was stopped: skip it, it is asked again
                    continue
                cache[r["key"]] = r
    return cache


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--seeds", nargs="*", type=int)
    ap.add_argument("--scenarios", nargs="*")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=None, help="output folder (default results/llm or results/llm_mock)")
    ap.add_argument("--workers", type=int, default=1,
                    help="demand paths run in parallel (each path keeps its scenarios in order, so prefix sharing holds)")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(ROOT / "config.yaml"))
    out = Path(args.out) if args.out else ROOT / "results" / ("llm_mock" if (args.mock or args.dry_run) else "llm")
    if args.dry_run:
        out = ROOT / "results" / "llm_dryrun"
    out.mkdir(parents=True, exist_ok=True)
    cache_path = out / "calls.jsonl"
    cache = {} if args.dry_run else load_cache(cache_path)
    sink_f = None if args.dry_run else open(cache_path, "a", encoding="utf-8")

    lock = threading.Lock()

    def sink(rec):
        if sink_f:
            with lock:
                sink_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                sink_f.flush()

    models = [m for m in cfg["models"] if (args.models and m["id"] in args.models)
              or (not args.models and not m.get("optional", False))]
    seeds = args.seeds if args.seeds is not None else cfg["experiment"]["seeds"]
    scs = [s for s in build_scenarios(cfg) if s.system in cfg["experiment"]["systems"]
           and (not args.scenarios or s.name in args.scenarios)]
    targets = equilibrium_targets(cfg)
    total_new = 0
    runs_rows, logs = [], []
    import time as _time
    prog = {"n": 0, "t0": _time.time(), "total": 1}
    every = 20

    def on_call():
        with lock:
            prog["n"] += 1
            n, tot = prog["n"], prog["total"]
            if n % every == 0 or n == tot:
                el = _time.time() - prog["t0"]
                left = el / n * max(0, tot - n)
                print(f"  ... {n:,} / {tot:,} new calls ({100 * n / tot:.0f}%), {el / 60:.1f} min so far, "
                      f"about {left / 60:.0f} min left", flush=True)

    def run_path(m, client, seed):
        nonlocal total_new
        dem = demand_path(seed, cfg["chain"]["horizon"], cfg["demand"]["low"], cfg["demand"]["high"])
        for sc in scs:                      # scenarios of one path in order: identical prompts reuse one answer
            mock = MockLLM(targets, k=2.5, seed=seed) if (args.mock or args.dry_run) else None
            pol = LLMPolicy(m["id"], seed, cfg, cache, sink, client=client, mock=mock, model_name=m["model"],
                            on_call=None if args.dry_run else on_call)
            sim = SupplyChainSim(cfg, sc, dem, seed=seed)
            log = sim.run(pol)
            s = sim.summary()
            s.update(model=m["id"], seed=seed, scenario=sc.name, system=sc.system, branch=sc.branch,
                     hit=sc.hit, weight=sc.weight, new_calls=pol.calls, parse_fail=pol.parse_fail)
            for r in log:
                r.update(model=m["id"], seed=seed, scenario=sc.name,
                         reason=pol.reasons.get((r["echelon"], r["day"]), ""))
            with lock:
                total_new += pol.calls
                runs_rows.append(s)
                logs.extend(log)
                print(f"[{m['id']}] seed {seed} {sc.name:20s} cost {s['cost_total']:8.1f}  new calls {pol.calls:3d}"
                      f"  parse fails {pol.parse_fail}", flush=True)

    for m in models:
        client = None if (args.mock or args.dry_run) else LLMClient(m, cfg)
        # expected new calls: 664 per path by the branching of the six scenarios, minus answers already stored
        done = sum(1 for r in cache.values() if r.get("model") == m["id"] and r.get("seed") in seeds
                   and str(r.get("key", "")).startswith(f"{m['id']}:{m['model']}|"))
        per_path = 664 if len(scs) == 6 else len(scs) * cfg['chain']['horizon'] * 4
        prog.update(n=0, t0=_time.time(), total=max(1, per_path * len(seeds) - done))
        if not args.dry_run:
            print(f"[{m['id']}] {len(seeds)} demand path(s): about {prog['total']:,} new calls to make "
                  f"({done:,} already stored)", flush=True)
        if args.workers <= 1:
            for seed in seeds:
                run_path(m, client, seed)
        else:
            with ThreadPoolExecutor(max_workers=args.workers) as ex:
                for f in [ex.submit(run_path, m, client, seed) for seed in seeds]:
                    f.result()              # re-raise the first error (e.g. a bad key) instead of hiding it
    if sink_f:
        sink_f.close()
    if args.dry_run:
        per = total_new / max(1, len(models) * len(seeds))
        print(f"\nAPI calls needed: {total_new} ({per:.0f} per model-seed; without prefix sharing "
              f"{len(scs) * cfg['chain']['horizon'] * 4} per model-seed)")
        return
    # merge with earlier runs of other models, so running one model at a time keeps every model's results
    run_ids = {m["id"] for m in models}
    for fname, rows in (("runs.csv", runs_rows), ("daily_log.csv", logs)):
        new = pd.DataFrame(rows)
        f = out / fname
        if f.exists():
            old = pd.read_csv(f)
            new = pd.concat([old[~old.model.isin(run_ids)], new], ignore_index=True)
        new.to_csv(f, index=False)
    print(f"\nsaved {len(runs_rows)} runs → {out}  (new API calls this session: {total_new})")


if __name__ == "__main__":
    main()
