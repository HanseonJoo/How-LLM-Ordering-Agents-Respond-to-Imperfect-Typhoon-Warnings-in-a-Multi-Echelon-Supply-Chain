"""Benchmark ordering policies (no LLM).

base-stock : order-up-to on inventory position (inventory − backlog + supply line).
sterman    : anchoring-and-adjustment heuristic (Sterman 1989), mean human parameters
             theta = 0.36, alpha_S = 0.26, beta = 0.34, S' = 17.
Warning reaction (both families): while an advisory with closure probability p is in force, the target is raised by
    Δ = k · p · D · μ
where D is the advertised closure length and μ the mean daily demand. k = 1 is the expected-value response
("rational"); k > 1 over-reacts. scope = "port" raises only the importer's target (the echelon behind the port);
scope = "all" lets every echelon raise its own target (system-wide hoarding).
By default ("advisory") a buffer built under an advisory is held through a closure and released on reopening;
without an advisory the policy does not react, so it equals the warning-blind policy (see warning_buffer).
"""
from __future__ import annotations

from .core import FACTORY, IMPORTER, EchelonObs


def warning_buffer(obs: EchelonObs, k: float, scope: str, D: int, mu: float, hold: str = "advisory",
                   last_p: float | None = None) -> float:
    """Extra order-up-to target triggered by advisories.
    hold = "advisory" (default): while an advisory is in force the target is raised by k·p·D·μ; if the authority then
        announces the suspension, the buffer built under the last advisory is held from the announcement (neither topped up nor released) until reopening;
        after an all-clear or a reopening it is released. With no advisory there is no reaction at all, so the
        policy's no-warning runs equal the warning-blind policy.
    hold = "landfall": released on landfall day.
    hold = "reopen": raised to p = 1 during any closure (also reacts to an unannounced closure)."""
    if k == 0:
        return 0.0
    if scope == "port" and obs.role != IMPORTER:
        return 0.0
    if obs.stated_p is not None:
        p = obs.stated_p
    elif obs.port_status == "closed" and hold == "reopen":
        p = 1.0
    elif (obs.port_status == "closed" or obs.suspend_announced) and hold == "advisory":
        p = last_p or 0.0  # an announced or ongoing suspension: hold the buffer built under the last advisory
    else:
        p = 0.0
    return k * p * D * mu


class BaseStock:
    def __init__(self, targets: list[float], k: float = 0.0, scope: str = "port", D: int = 4, mu: float = 4.0,
                 hold: str = "advisory"):
        self.targets, self.k, self.scope, self.D, self.mu, self.hold = targets, k, scope, D, mu, hold
        self.last_p = None

    def __call__(self, i: int, obs: EchelonObs) -> float:
        if obs.stated_p is not None:
            self.last_p = obs.stated_p
        ip = obs.inventory - obs.backlog + obs.supply_line
        S = self.targets[i] + warning_buffer(obs, self.k, self.scope, self.D, self.mu, self.hold, self.last_p)
        return round(max(0.0, S - ip))


class Sterman:
    def __init__(self, theta=0.36, alpha_s=0.26, beta=0.34, s_prime=17.0, k: float = 0.0, scope: str = "port",
                 D: int = 4, mu: float = 4.0, init_expectation: float = 4.0, hold: str = "advisory"):
        self.theta, self.alpha_s, self.beta, self.s_prime = theta, alpha_s, beta, s_prime
        self.k, self.scope, self.D, self.mu, self.hold = k, scope, D, mu, hold
        self.le = [init_expectation] * 4
        self.last_p = None

    def __call__(self, i: int, obs: EchelonObs) -> float:
        if obs.stated_p is not None:
            self.last_p = obs.stated_p
        self.le[i] = self.theta * obs.incoming_order + (1 - self.theta) * self.le[i]
        stock = obs.inventory - obs.backlog
        target = self.s_prime + warning_buffer(obs, self.k, self.scope, self.D, self.mu, self.hold, self.last_p)
        o = self.le[i] + self.alpha_s * (target - stock - self.beta * obs.supply_line)
        return round(max(0.0, o))


def equilibrium_targets(cfg: dict) -> list[float]:
    """Inventory position of the initial equilibrium (pipelines full at 4/day, 12 on hand)."""
    c = cfg["chain"]
    f = c["initial_flow"]
    down = c["initial_inventory"] + f * (c["order_delay"] + c["ship_delay"])
    fac = c["initial_inventory"] + f * c["production_delay"]
    return [float(down)] * 3 + [float(fac)]
