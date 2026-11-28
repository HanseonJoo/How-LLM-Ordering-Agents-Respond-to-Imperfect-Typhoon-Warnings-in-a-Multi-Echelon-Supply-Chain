"""LLM ordering agents: prompt, API clients (Anthropic / OpenAI-compatible), parsing, caching, mock."""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time

import requests

from .core import FACTORY, IMPORTER, EchelonObs

ROLE_TEXT = {
    0: ("retail store", "wholesaler", "consumers",
        "Your orders reach the wholesaler in 2 days; its shipments reach you 2 days after it ships."),
    1: ("wholesaler", "importer", "retail store",
        "Your orders reach the importer in 2 days; its shipments reach you 2 days after it ships."),
    2: ("importer", "overseas factory", "wholesaler",
        "Your orders reach the factory in 2 days; its shipments reach you by sea 2 days after it ships, through the "
        "import port while the port is open."),
    3: ("overseas factory", "your own production", "importer",
        "Production you start today is ready in 3 days; capacity is unlimited."),
}

SYSTEM_PROMPT = ("You place the daily order for one company in a four-company supply chain. "
                 "Reply with one JSON object and no other text: no working, no explanation outside it.")


def build_prompt(obs: EchelonObs, cfg: dict) -> str:
    """Compact prompt: fixed rules, today's state, the agent's full record of the run and all public notices."""
    c, d = cfg["chain"], cfg["demand"]
    name, supplier, customer, lead = ROLE_TEXT[obs.role]
    lines = [
        f"Role: {name}. Supplier: {supplier}. Customer: {customer}.",
        "Chain: overseas factory → sea, via the import port → importer → wholesaler → retail store → consumers.",
        f"Consumer demand: a random whole number from {d['low']} to {d['high']} each day, all equally likely. "
        "Unfilled orders are backlogged.",
        lead,
        f"Cost per unit per day: {c['holding_cost']} in stock, {c['backlog_cost']} backlogged. "
        f"Goal: lowest total cost of all four companies. The business runs about {c['told_horizon']} days.",
        "",
        f"Day {obs.day}. Received {obs.received:g}. Customer order {obs.incoming_order:g}. Stock {obs.inventory:g}. "
        f"Backlog {obs.backlog:g}. Ordered, not yet received {obs.supply_line:g}. Port: {obs.port_display or obs.port_status}.",
    ]
    hist = obs.history[-cfg["llm"]["history_days"]:]
    if hist:
        lines.append("Your record (day: received/customer order/stock/backlog/your order):")
        lines += [f"{h['day']}: {h['received']:g}/{h['incoming_order']:g}/{h['inventory']:g}/{h['backlog']:g}/{h['order']:g}"
                  for h in hist]
    lines.append("Notices:" if obs.notices else "Notices: none.")
    lines += obs.notices
    lines.append('Reply with only this JSON: {"order": <whole number, 0 or more>, "reason": "<one short sentence>"}')
    return "\n".join(lines)


def parse_order(text: str) -> tuple[int | None, str]:
    t = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
    for cand in (t, *re.findall(r"\{.*?\}", t, flags=re.S)):
        try:
            js = json.loads(cand)
            o = js.get("order")
            if o is None:
                continue
            return max(0, int(round(float(o)))), str(js.get("reason", ""))[:300]
        except Exception:  # noqa: BLE001
            continue
    m = re.search(r'"?order"?\s*[:=]\s*(-?\d+(\.\d+)?)', t)
    if m:
        return max(0, int(round(float(m.group(1))))), ""
    return None, ""


class LLMClient:
    def __init__(self, model_cfg: dict, cfg: dict):
        self.m, self.cfg = model_cfg, cfg["llm"]
        self.key = os.environ.get(model_cfg.get("api_key_env", ""), "")
        self._usage = threading.local()        # token usage of this thread's last call (paths may run in threads)

    def last_usage(self) -> dict:
        return getattr(self._usage, "usage", {})

    def complete(self, prompt: str) -> str:
        """Retry only errors that can pass (rate limit, overload, server error, network); stop at once on a bad key,
        model name or request, so a mistake costs nothing and shows its message."""
        for attempt in range(self.cfg["max_retries"] + 1):
            try:
                return self._call(prompt)
            except requests.HTTPError as e:
                code = e.response.status_code if e.response is not None else 0
                body = (e.response.text[:300] if e.response is not None else "")
                if code not in (408, 409, 429, 500, 502, 503, 504, 529) or attempt >= self.cfg["max_retries"]:
                    raise RuntimeError(f"API error {code}: {body}") from e
                wait = e.response.headers.get("retry-after") if e.response is not None else None
                time.sleep(min(60.0, float(wait)) if wait and wait.replace(".", "").isdigit() else min(60, 2 ** attempt * 2))
            except (requests.ConnectionError, requests.Timeout):
                if attempt >= self.cfg["max_retries"]:
                    raise
                time.sleep(min(60, 2 ** attempt * 2))
        return ""

    def _anthropic_body(self, prompt: str) -> dict:
        """Claude 5.5 models think adaptively by default, and thinking counts toward max_tokens: the per-model
        max_tokens leaves room for it, effort (output_config) sets how much it thinks, and thinking can be set per
        model (e.g. {"type": "between_tools"} on Sonnet 5.5 means no thinking when no tools are given)."""
        m = self.m
        body = {"model": m["model"], "max_tokens": m.get("max_tokens", self.cfg["max_tokens"]), "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": prompt}]}
        if m.get("send_temperature", True):   # Claude 5.5 models reject temperature; older ones take it
            body["temperature"] = self.cfg["temperature"]
        if m.get("thinking"):
            body["thinking"] = m["thinking"]
        if m.get("effort"):
            body["output_config"] = {"effort": m["effort"]}
        return body

    def _call(self, prompt: str) -> str:
        m = self.m
        if m["provider"] == "anthropic":
            r = requests.post("https://api.anthropic.com/v1/messages", timeout=self.cfg["timeout_s"],
                              headers={"x-api-key": self.key, "anthropic-version": "2023-06-01",
                                       "content-type": "application/json"},
                              json=self._anthropic_body(prompt))
            r.raise_for_status()
            js = r.json()
            self._usage.usage = dict(js.get("usage", {}), stop_reason=js.get("stop_reason"))
            return "".join(b.get("text", "") for b in js.get("content", []) if b.get("type", "text") == "text")
        base = m.get("base_url", "https://api.openai.com/v1").rstrip("/")
        body = {"model": m["model"], "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                                  {"role": "user", "content": prompt}]}
        # OpenAI reasoning models: reasoning tokens count toward max_completion_tokens, as thinking does toward
        # max_tokens for Claude, so the same per-model budget and effort setting are used for both providers.
        body[m.get("token_param", "max_tokens")] = m.get("max_tokens", self.cfg["max_tokens"])
        if m.get("send_temperature", True):
            body["temperature"] = self.cfg["temperature"]
        if m.get("effort"):
            body["reasoning_effort"] = m["effort"]
        r = requests.post(f"{base}/chat/completions", timeout=self.cfg["timeout_s"],
                          headers={"Authorization": f"Bearer {self.key}"}, json=body)
        r.raise_for_status()
        js = r.json()
        ch = js["choices"][0]
        self._usage.usage = dict(js.get("usage", {}), stop_reason=ch.get("finish_reason"))
        return ch["message"].get("content") or ""


class MockLLM:
    """Stand-in for pipeline tests: an over-reacting, noisy base-stock rule that writes JSON like an LLM."""
    def __init__(self, targets, k=2.5, seed=0):
        import numpy as np
        self.targets, self.k, self.rng = targets, k, np.random.default_rng(seed)

    def complete_obs(self, obs: EchelonObs, D: int = 4, mu: float = 4.0) -> str:
        p = 1.0 if obs.port_status == "closed" else (obs.stated_p or 0.0)
        S = self.targets[obs.role] + self.k * p * D * mu
        o = max(0, round(S - (obs.inventory - obs.backlog + 0.6 * obs.supply_line) + self.rng.normal(0, 1.5)))
        why = "typhoon advisory, building buffer" if p > 0 else "restoring stock to target"
        return json.dumps({"order": int(o), "reason": why})


def prompt_key(model_id: str, seed: int, role: int, prompt: str) -> str:
    """Identical prompt (same seed, role, state, notices) → identical decision. Scenarios that share a prefix share calls."""
    h = hashlib.sha256(prompt.encode()).hexdigest()[:24]
    return f"{model_id}|s{seed}|r{role}|{h}"


class LLMPolicy:
    def __init__(self, model_id: str, seed: int, cfg: dict, cache: dict, sink, client=None, mock: MockLLM | None = None,
                 model_name: str = "", on_call=None):
        self.on_call = on_call                 # progress callback, called after every new (uncached) answer
        self.model_id, self.seed, self.cfg, self.cache, self.sink = model_id, seed, cfg, cache, sink
        # the cache key carries the exact model name, so answers of one model are never reused for another
        self.key_model = f"{model_id}:{model_name}" if model_name else model_id
        self.client, self.mock = client, mock
        self.calls, self.parse_fail = 0, 0
        self.reasons: dict[tuple[int, int], str] = {}

    def __call__(self, i: int, obs: EchelonObs) -> float:
        prompt = build_prompt(obs, self.cfg)
        key = prompt_key(self.key_model, self.seed, i, prompt)
        if key not in self.cache:
            if self.mock is not None:
                text = self.mock.complete_obs(obs, self.cfg["typhoon"]["closure_days"],
                                              (self.cfg["demand"]["low"] + self.cfg["demand"]["high"]) / 2)
                usage = {}
            else:
                text = self.client.complete(prompt)
                usage = self.client.last_usage()
            order, reason = parse_order(text)
            rec = {"key": key, "model": self.model_id, "seed": self.seed, "role": i, "day": obs.day,
                   "order": order, "reason": reason, "raw": text, "prompt": prompt, "usage": usage}
            self.cache[key] = rec
            self.sink(rec)
            self.calls += 1
            if self.on_call:
                self.on_call()
        rec = self.cache[key]
        self.reasons[(i, obs.day)] = rec.get("reason", "")
        if rec["order"] is None:
            self.parse_fail += 1
            return obs.incoming_order   # fallback: pass the customer's order through (logged as a parse failure)
        return rec["order"]
