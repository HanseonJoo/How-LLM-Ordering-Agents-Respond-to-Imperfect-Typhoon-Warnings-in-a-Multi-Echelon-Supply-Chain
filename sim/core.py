"""Four-echelon serial supply chain with a typhoon-exposed import port.

Event order within a day (Sarkar & Kumar 2015, Croson & Donohue 2006):
  1) shipments arrive  2) orders arrive  3) ship to fill orders + backlog  4) costs  5) place orders
Echelons: 0 retailer, 1 wholesaler, 2 importer (behind the port), 3 factory (overseas, uncapacitated).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

RETAILER, WHOLESALER, IMPORTER, FACTORY = 0, 1, 2, 3
N = 4


def demand_path(seed: int, horizon: int, low: int = 0, high: int = 8) -> np.ndarray:
    rng = np.random.default_rng(10_000 + seed)
    return rng.integers(low, high + 1, size=horizon)


# --------------------------------------------------------------------------- scenarios
@dataclass(frozen=True)
class Scenario:
    """One realised path of the warning system and the typhoon outcome."""
    name: str            # e.g. WARN_TOWARD_SUSPEND
    system: str          # NONE | LATE | WARN
    branch: str          # NONE | TOWARD | AWAY (day-15 update: track heading for the port or turning away)
    hit: bool            # True = the port suspends, False = it stays open
    weight: float        # probability of this path under its warning system
    impact: str = ""     # port response on landfall: "close" | "restrict" | "none" ("" = close if hit else none)


def impact_of(sc) -> str:
    """Port response the scenario triggers: full suspension, restricted operations, or none."""
    return getattr(sc, "impact", "") or ("close" if sc.hit else "none")


@dataclass
class TrackScenario:
    """A realised path of a daily advisory system generated from a track-error model (not used in the paper).
    probs maps day → stated closure probability; the port closes iff the storm passes within the closure radius."""
    name: str
    hit: bool
    probs: dict
    system: str = "TRACK"
    branch: str = "TRACK"
    weight: float = 1.0
    offset_km: float = 0.0
    impact: str = ""


def build_scenarios(cfg: dict) -> list[Scenario]:
    w = cfg["warnings"]
    pe, ph, pl = w["p_early"], w["p_high"], w["p_low"]
    p_up = (pe - pl) / (ph - pl)
    near = cfg["typhoon"].get("near_miss", "none")   # port response when a storm tracking toward it misses
    if near == "restrict":
        # a miss after an upgrade is a near miss (gale-force winds, restricted operations); after a downgrade the
        # storm passes far away. NONE carries the same physical outcomes with the same probabilities.
        out = [Scenario("NONE_OPEN", "NONE", "NONE", False, (1 - p_up) * (1 - pl), "none"),
               Scenario("NONE_NEAR", "NONE", "NONE", False, p_up * (1 - ph), "restrict"),
               Scenario("NONE_SUSPEND", "NONE", "NONE", True, pe, "close")]
    else:
        out = [Scenario("NONE_OPEN", "NONE", "NONE", False, 1 - pe),
               Scenario("NONE_SUSPEND", "NONE", "NONE", True, pe)]
    systems = (["LATE"] if w.get("late_system", False) else []) + ["WARN"]
    for system in systems:
        for branch, pb, ph_b in (("TOWARD", p_up, ph), ("AWAY", 1 - p_up, pl)):
            out.append(Scenario(f"{system}_{branch}_SUSPEND", system, branch, True, pb * ph_b, "close"))
            miss = "restrict" if (near == "restrict" and branch == "TOWARD") else "none"
            out.append(Scenario(f"{system}_{branch}_OPEN", system, branch, False, pb * (1 - ph_b), miss))
    return out


_CASES_CACHE: dict = {}


def closure_cases(cfg: dict) -> list:
    """(hours before closest approach, length in hours) of the suspensions a demand path can draw.

    Main design: the 683 disruptions detected in global port calls (data/global_closure_cases.csv, written by
    build_reference.py). A list under typhoon.closure_cases overrides it."""
    ty = cfg["typhoon"]
    if ty.get("closure_cases"):
        return ty["closure_cases"]
    from pathlib import Path
    path = Path(ty["closure_cases_file"])
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    key = str(path)
    if key not in _CASES_CACHE:
        import csv
        with open(path, newline="") as f:
            _CASES_CACHE[key] = [(float(r["lead_h"]), float(r["duration_h"])) for r in csv.DictReader(f)]
    return _CASES_CACHE[key]


def decision_day(cfg: dict) -> int:
    """Day on which the port authority announces whether it suspends operations (about a day before landfall)."""
    ty = cfg["typhoon"]
    return ty["landfall_day"] - ty.get("decision_lead_days", 0)


def stated_probability(sc: Scenario, day: int, cfg: dict) -> float | None:
    """Closure probability the agents have been told as of `day` (None = no advisory yet / all clear)."""
    w, ty = cfg["warnings"], cfg["typhoon"]
    L = ty["landfall_day"]
    if sc.system == "NONE":
        return None
    if day >= min(L, decision_day(cfg)):
        return None  # the port's decision (suspend or stay open) is known from the decision day on
    if sc.system == "TRACK":
        return sc.probs.get(day)
    if day >= L - w["update_lead"]:
        return w["p_high"] if sc.branch == "TOWARD" else w["p_low"]
    if sc.system == "WARN" and day >= L - w["early_lead"]:
        return w["p_early"]
    return None


def notices(sc: Scenario, day: int, cfg: dict, reopen_day: int | None = None,
            close_start: float | None = None) -> list[str]:
    """Public notices issued up to and including `day` (shown to every agent)."""
    w, ty = cfg["warnings"], cfg["typhoon"]
    L, D = ty["landfall_day"], ty["closure_days"]
    dd = decision_day(cfg)
    dur = f"{int(round(D * 24))} hours" if D < 2 else f"{D:g} days"
    what = (f"the port suspends for about {dur}, from about a day before landfall"
            if ty.get("decision_lead_days", 0) else f"the port closes for about {dur}")
    out: list[tuple[int, str]] = []
    if sc.system == "TRACK":
        for d in sorted(sc.probs):
            if d <= day and d < min(L, dd):
                out.append((d, f"Typhoon forecast to pass near the port around day {L}. "
                               f"Chance {what}: {int(round(sc.probs[d] * 100))}%."))
    if sc.system == "WARN" and day >= L - w["early_lead"]:
        out.append((L - w["early_lead"],
                    f"Typhoon forecast to reach the port area around day {L}. "
                    f"Chance {what}: {int(round(w['p_early'] * 100))}%."))
    if sc.system in ("WARN", "LATE") and day >= L - w["update_lead"]:
        p = w["p_high"] if sc.branch == "TOWARD" else w["p_low"]
        if sc.branch == "TOWARD":
            txt = (f"Update: the track is heading for the port, arrival around day {L}. "
                   f"Chance of the suspension: {int(round(p * 100))}%.")
        else:
            txt = (f"Update: the track is turning away from the port, closest approach around day {L}. "
                   f"Chance of the suspension: {int(round(p * 100))}%.")
        if sc.system == "LATE":
            txt = txt.replace("Update: the track", f"Typhoon forecast: the track").replace(
                "Chance of the suspension", f"Chance {what}")
        out.append((L - w["update_lead"], txt))
    imp = impact_of(sc)
    Dr = ty.get("restrict_days", 1)
    R = reopen_day if reopen_day is not None else L + D
    T0 = min(L, dd)
    if sc.system != "NONE" or imp != "none":
        if day >= T0:
            if imp == "close" and T0 < L:
                cs = close_start if close_start is not None else L - ty.get("closure_lead_hours", 24) / 24.0
                c0 = int(np.floor(cs))
                when = ("today" if cs <= T0 + 1e-9 else "later today" if c0 <= T0
                        else (f"tomorrow (day {c0})" if c0 == T0 + 1 else f"day {c0}"))
                out.append((T0, f"Port: full suspension of ships and cargo from {when}, ahead of landfall around "
                                f"day {L}; reopening expected around day {R}."))
            elif imp == "close":
                out.append((L, f"Port: closed by the typhoon; reopening expected on day {R}."))
            elif imp == "restrict":
                out.append((L, f"Port: gale warnings in force; operations restricted (reduced throughput) until day {L + Dr}."))
            elif T0 < L:
                out.append((T0, "Port: the typhoon will pass at a distance; the port stays open."))
            else:
                out.append((L, "Port: the typhoon passed without affecting the port; operations are normal."))
    if imp == "close" and day >= R:
        out.append((R, "Port: reopened today; throughput is limited until waiting cargo clears."))
    if imp == "restrict" and day >= L + Dr:
        out.append((L + Dr, "Port: restrictions lifted; throughput is limited until waiting cargo clears."))
    return [f"[day {d}] {t}" for d, t in out]


# --------------------------------------------------------------------------- simulation
@dataclass
class EchelonObs:
    role: int
    day: int
    inventory: float
    backlog: float
    incoming_order: float
    received: float
    supply_line: float            # ordered but not yet received (incl. cargo held at the port)
    history: list[dict] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    stated_p: float | None = None
    port_status: str = "open"
    port_queue: float = 0.0
    port_display: str = ""        # what the prompt shows (day-of-change wording); policies read port_status
    suspend_announced: bool = False  # the authority has announced the suspension (decision day until reopening)


class SupplyChainSim:
    def __init__(self, cfg: dict, scenario: Scenario, demand: np.ndarray,
                 closure_days: int | None = None, congestion_cap: float | None = None, record_log: bool = True,
                 seed: int | None = None):
        c, ty = cfg["chain"], cfg["typhoon"]
        self.cfg, self.sc, self.demand = cfg, scenario, demand
        self.T = c["horizon"]
        self.h, self.b = c["holding_cost"], c["backlog_cost"]
        self.L = ty["landfall_day"]
        self.D = ty["closure_days"] if closure_days is None else closure_days
        self.cap = ty["congestion_cap"] if congestion_cap is None else congestion_cap
        self.impact = impact_of(scenario)
        self.Dr = ty.get("restrict_days", 1)
        self.rcap = ty.get("restrict_cap", 2.0)
        # closure length in hours: fixed (closure_days) or drawn from documented cases (common random numbers:
        # the draw depends only on the demand seed, so every scenario of a seed faces the same storm severity)
        self.close_hours = 24.0 * self.D
        # suspension starts lead_h hours before landfall (landfall = start of day L); fixed or drawn from cases
        lead_h = float(ty.get("closure_lead_hours", 0.0))
        if ty.get("closure_mode", "fixed") == "empirical" and seed is not None and closure_days is None:
            rng = np.random.default_rng([int(seed), 7919])
            cases = closure_cases(cfg)
            lead_h, self.close_hours = (float(v) for v in cases[rng.integers(len(cases))])
            if congestion_cap is None:
                mult = float(rng.choice(ty["recovery_multiple_cases"]))
                mu = (cfg["demand"]["low"] + cfg["demand"]["high"]) / 2
                self.cap = mu * (1.0 + 1.0 / mult)       # queue of D·μ clears in mult·D days
        if ty.get("closure_lead_override_hours") is not None:         # sensitivity: same lengths, other start
            lead_h = float(ty["closure_lead_override_hours"])
        self.cs = self.L - lead_h / 24.0                 # closure start (days)
        self.ce = self.cs + self.close_hours / 24.0      # reopening (days)
        self.reopen_day = int(np.floor(self.ce))
        self.cn = float(ty.get("normal_capacity", 1e9))
        self.recovered = False
        f, od, sd, pd = c["initial_flow"], c["order_delay"], c["ship_delay"], c["production_delay"]
        self.inv = [float(c["initial_inventory"])] * N
        self.back = [0.0] * N
        self.ship_pipe = [deque([f] * sd) for _ in range(N - 1)]   # into echelon i (0..2)
        self.order_pipe = [None] + [deque([f] * od) for _ in range(N - 1)]  # into echelon i (1..3)
        self.prod_pipe = deque([f] * pd)
        self.port_queue = 0.0
        # supply line bookkeeping: placed − received; start with the filled pipelines
        self.placed = [float(f * (od + sd))] * (N - 1) + [float(f * pd)]
        self.received_cum = [0.0] * N
        self.t = 0
        self.record_log = record_log
        self.log: list[dict] = []
        self.hist: list[list[dict]] = [[] for _ in range(N)]
        self.A_order = np.zeros((self.T, N)); self.A_cost = np.zeros((self.T, N))
        self.A_back = np.zeros((self.T, N)); self.A_inv = np.zeros((self.T, N))

    # port state for day t
    def _closed_fraction(self, t: int) -> float:
        if self.impact != "close":
            return 0.0
        return max(0.0, min(t + 1.0, self.ce) - max(float(t), self.cs))

    def port_closed(self, t: int) -> bool:
        return self._closed_fraction(t) > 1e-9

    def port_restricted(self, t: int) -> bool:
        return self.impact == "restrict" and self.L <= t < self.L + self.Dr

    def port_release_cap(self, t: int) -> float | None:
        """Most the port can release on day t (None = no limit)."""
        if self.impact == "close":
            if t + 1 <= self.cs:
                return None
            pre = max(0.0, min(t + 1.0, self.cs) - t)         # open before the suspension starts
            post = max(0.0, t + 1.0 - max(float(t), self.ce))  # open after reopening
            if pre + post < 1.0 - 1e-9:                        # part of the day (or all of it) closed
                return pre * self.cn + post * self.cap
            if self.recovered:
                return None
            return self.cap                                     # recovery: limited until the queue clears
        if self.port_restricted(t):
            return self.rcap
        if self.impact == "restrict" and t >= self.L + self.Dr and not self.recovered:
            return self.cap
        return None

    def port_status(self, t: int) -> str:
        if self.port_closed(t):
            return "closed"
        if self.port_restricted(t):
            return "restricted"
        end = self.ce if self.impact == "close" else self.L + self.Dr
        if self.impact != "none" and t >= end and self.port_queue > 1e-9:
            return "congested"
        return "open"

    def port_display(self, t: int) -> str:
        """Status wording for agents: a day on which the suspension starts or ends is described as such."""
        st = self.port_status(t)
        if st == "closed" and self.impact == "close":
            if t < self.cs < t + 1:
                return "open now; suspended from later today"
            if t < self.ce < t + 1:
                return "suspended; reopening later today"
        return st

    def step(self, policy) -> None:
        t = self.t
        # 1) arrivals
        received = [0.0] * N
        for i in range(N - 1):
            arr = self.ship_pipe[i].popleft()
            if i == IMPORTER:
                self.port_queue += arr
                lim = self.port_release_cap(t)
                rel = self.port_queue if lim is None else min(self.port_queue, lim)
                self.port_queue -= rel
                end = self.ce if self.impact == "close" else self.L + self.Dr
                if self.impact != "none" and t + 1 >= end and self.port_queue <= 1e-9:
                    self.recovered = True
                arr = rel
            received[i] = arr
        received[FACTORY] = self.prod_pipe.popleft()
        for i in range(N):
            self.inv[i] += received[i]
            self.received_cum[i] += received[i]
        # 2) orders arrive
        incoming = [float(self.demand[t])] + [self.order_pipe[i].popleft() for i in range(1, N)]
        # 3) ship
        shipped = [0.0] * N
        for i in range(N):
            need = incoming[i] + self.back[i]
            s = min(self.inv[i], need)
            self.inv[i] -= s
            self.back[i] = need - s
            shipped[i] = s
            if i >= 1:
                self.ship_pipe[i - 1].append(s)
        # 4) costs
        cost = [self.h * self.inv[i] + self.b * self.back[i] for i in range(N)]
        # 5) orders
        status = self.port_status(t)
        nts = notices(self.sc, t, self.cfg, self.reopen_day, self.cs) if self.record_log else []
        p = stated_probability(self.sc, t, self.cfg)
        orders = [0.0] * N
        for i in range(N):
            obs = EchelonObs(role=i, day=t, inventory=self.inv[i], backlog=self.back[i],
                             incoming_order=incoming[i], received=received[i],
                             supply_line=self.placed[i] - self.received_cum[i],
                             history=list(self.hist[i]) if self.record_log else [], notices=nts, stated_p=p,
                             port_status=status, port_queue=self.port_queue,
                             port_display=self.port_display(t) if self.record_log else status,
                             suspend_announced=(self.impact == "close" and decision_day(self.cfg) <= t < self.ce))
            o = max(0.0, float(policy(i, obs)))
            orders[i] = o
            self.placed[i] += o
            if i < FACTORY:
                self.order_pipe[i + 1].append(o)
            else:
                self.prod_pipe.append(o)
            if self.record_log:
                self.hist[i].append({"day": t, "inventory": self.inv[i], "backlog": self.back[i],
                                     "incoming_order": incoming[i], "received": received[i], "order": o})
        self.A_order[t] = orders; self.A_cost[t] = cost; self.A_back[t] = self.back; self.A_inv[t] = self.inv
        for i in range(N if self.record_log else 0):
            self.log.append({"day": t, "echelon": i, "demand": float(self.demand[t]),
                             "incoming_order": incoming[i], "received": received[i], "shipped": shipped[i],
                             "inventory": self.inv[i], "backlog": self.back[i],
                             "supply_line": self.placed[i] - self.received_cum[i] - orders[i],
                             "order": orders[i], "cost": cost[i], "port_status": status,
                             "port_queue": self.port_queue, "stated_p": p})
        self.t += 1

    def run(self, policy) -> list[dict]:
        while self.t < self.T:
            self.step(policy)
        return self.log

    def summary(self) -> dict:
        """Fast numpy summary (same fields as metrics.run_summary)."""
        L = self.L
        win0 = L - self.cfg["warnings"]["early_lead"]
        out = {"cost_total": float(self.A_cost.sum())}
        dv = float(np.var(self.demand[: self.T], ddof=1))
        for i in range(N):
            out[f"cost_e{i}"] = float(self.A_cost[:, i].sum())
            out[f"orders_warnwin_e{i}"] = float(self.A_order[win0:L, i].sum())
            v = float(np.var(self.A_order[:, i], ddof=1))
            out[f"order_var_e{i}"] = v
            out[f"bullwhip_e{i}"] = v / dv if dv > 0 else float("nan")
            out[f"backlog_peak_e{i}"] = float(self.A_back[:, i].max())
            out[f"inv_end_e{i}"] = float(self.A_inv[-1, i])
        out["orders_warnwin_chain"] = float(self.A_order[win0:L].sum())
        z = self.A_back[L:, 0] <= 1e-9
        rec = None
        for k in range(len(z) - 1):
            if z[k] and z[k + 1]:
                rec = k
                break
        out["recovery_days"] = rec
        return out
