"""Portafoglio: il piano più economico tra la policy e le regole.

Per una richiesta con certi pesi degli obiettivi si costruiscono:

- il piano della policy con i pesi della richiesta;
- i piani della policy con i pesi delle tre varianti del backend (``VARIANT_WEIGHTS``), se diversi
  da quelli della richiesta: la policy reagisce poco ai pesi, quindi un piano costruito "per FAST"
  può essere il più economico anche per i pesi di un'altra richiesta;
- i piani di EDD e di ATC con ogni k di ``ATC_K_VALUES``.

Si restituisce il piano col costo composto (``objective.cost``) più basso secondo i pesi della
richiesta; a parità vince la policy. Così il piano non è mai peggiore della migliore regola, e il
piano di una variante è il migliore tra quelli calcolati secondo i suoi pesi (decisione P5 in
``docs/decisioni.md``). I piani della policy con i pesi delle varianti si calcolano solo finché
c'è tempo (``deadline``); quello coi pesi della richiesta e le regole sempre.

La policy arriva come una qualsiasi ``Rule``: questo modulo non sa che modello c'è dietro.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter
from typing import Callable

from . import objective
from .plan import PlanResult
from .rules import edd, make_atc
from .schema import Instance
from .simulator import Rule, run

# k di ATC provati dal portafoglio (e dal metodo di riserva del servizio).
ATC_K_VALUES = (0.5, 1.0, 2.0, 4.0)

# Pesi dei tre piani come li chiede il backend (PlanAssembler.objectiveWeights) con i cursori di
# default (puntualità 5, setup 5). Da riallineare se il backend cambia la formula: un test in
# m2/tests/test_evaluate.py la ricalcola.
VARIANT_WEIGHTS = {
    "ECONOMIC": {"makespan": 0.095, "weighted_tardiness": 0.238, "setup": 0.667},
    "BALANCED": {"makespan": 0.167, "weighted_tardiness": 0.417, "setup": 0.417},
    "FAST": {"makespan": 0.667, "weighted_tardiness": 0.238, "setup": 0.095},
}


@dataclass
class Choice:
    """Il piano scelto e il costo di tutti i piani provati."""
    result: PlanResult                      # piano scelto (INFEASIBLE se nessuno è ammissibile)
    source: str                             # "POLICY", "POLICY@FAST", "EDD", "ATC k=0.5", ...
    cost: float | None                      # costo composto secondo i pesi della richiesta
    costs: dict[str, float | None] = field(default_factory=dict)
    policy_ms: float = 0.0                  # tempo speso nella policy
    policy_error: str | None = None         # eccezione della policy, se c'è stata

    @property
    def from_policy(self) -> bool:
        return self.source.startswith("POLICY")


def with_weights(inst: Instance, weights: dict[str, float]) -> Instance:
    return inst.model_copy(update={"objective_weights": dict(weights)})


def _same(a: dict[str, float] | None, b: dict[str, float]) -> bool:
    a = a or {}
    return all(abs(float(a.get(k, 0.0)) - float(v)) < 1e-6 for k, v in b.items())


def rule_plans(inst: Instance) -> list[tuple[str, PlanResult]]:
    """I piani delle regole, nell'ordine di preferenza a parità di costo."""
    return [("EDD", run(inst, edd, "EDD"))] + [
        (f"ATC k={k:g}", run(inst, make_atc(k), "ATC")) for k in ATC_K_VALUES]


def choose(inst: Instance, make_policy: Callable[[], Rule] | None = None,
           deadline: float | None = None) -> Choice:
    """Il piano più economico secondo i pesi di ``inst`` tra policy (se c'è) e regole.

    ``deadline`` è un istante di ``time.perf_counter()``: oltre quello non si calcolano altri
    piani della policy con i pesi delle varianti.
    """
    scale = objective.scales(inst)
    tried: list[tuple[str, PlanResult]] = []
    policy_ms, policy_error = 0.0, None
    if make_policy is not None:
        weights = [("POLICY", inst.objective_weights)] + [
            (f"POLICY@{v}", w) for v, w in VARIANT_WEIGHTS.items()
            if not _same(inst.objective_weights, w)]
        for i, (name, w) in enumerate(weights):
            if i > 0 and deadline is not None and perf_counter() > deadline:
                break
            t0 = perf_counter()
            try:
                target = inst if i == 0 else with_weights(inst, w)
                tried.append((name, run(target, make_policy(), "POLICY")))
            except Exception as exc:  # una policy rotta non deve far cadere il servizio
                policy_error = f"{type(exc).__name__}: {exc}"
                break
            finally:
                policy_ms += (perf_counter() - t0) * 1000
    tried += rule_plans(inst)

    costs: dict[str, float | None] = {}
    best: tuple[str, PlanResult, float] | None = None
    for name, res in tried:
        c = objective.cost(inst, res.kpis, scale) if res.status == "OK" and res.kpis else None
        costs[name] = c
        if c is not None and (best is None or c < best[2]):
            best = (name, res, c)
    if best is None:
        # nessun piano ammissibile: il primo risultato delle regole spiega perché
        name, res = tried[-len(ATC_K_VALUES) - 1]
        return Choice(res, name, None, costs, policy_ms, policy_error)
    return Choice(best[1], best[0], best[2], costs, policy_ms, policy_error)
