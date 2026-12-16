"""Portafoglio: il piano più economico tra la policy e le regole.

Per una richiesta con certi pesi degli obiettivi si costruiscono:

- il piano della policy con i pesi della richiesta;
- i piani della policy con i pesi di ``POLICY_WEIGHTS`` (le tre varianti del backend e quelle di
  prima del 16 dicembre), se diversi da quelli della richiesta: la policy reagisce poco ai pesi,
  quindi un piano costruito "per FAST" può essere il più economico anche per i pesi di un'altra
  richiesta;
- i piani di EDD e di ATC con ogni k di ``ATC_K_VALUES``;
- se i pesi della richiesta contano il costo in euro, i piani di ``make_cheapest`` (ogni attività
  sulla macchina meno cara che non la fa finire troppo tardi, con più tolleranze, in ordine EDD o
  ATC): policy e regole scelgono la macchina che finisce prima e non vedono mai il piano più
  economico (decisione P9).

Si restituisce il piano col costo composto (``objective.cost``) più basso secondo i pesi della
richiesta; a parità vince quello con meno ritardo pesato, poi la policy. Così il piano non è mai peggiore della migliore regola, e il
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
from .rules import edd, make_atc, make_cheapest
from .schema import Instance
from .simulator import Rule, run

# k di ATC provati dal portafoglio (e dal metodo di riserva del servizio).
ATC_K_VALUES = (0.5, 1.0, 2.0, 4.0)

# Regola della macchina meno cara (solo con la voce "cost"): quanto può far finire più tardi
# un'attività, in minuti, rispetto al modo più rapido (None = senza limite: il minimo assoluto, che
# può uscire dall'orizzonte), e i k di ATC con cui ordina le attività.
CHEAPEST_TOLERANCES_MIN = (None, 960, 480, 240, 120, 60)
CHEAPEST_ATC_K = (1.0, 2.0)

# Pesi dei tre piani come li chiede il backend (PlanAssembler.objectiveWeights, con
# AI_COST_OBJECTIVE=true) con i cursori di default (puntualità 5, setup 5): ECONOMIC = meno euro,
# FAST = finisce prima, BALANCED segue i cursori. Da riallineare se il backend cambia la formula.
VARIANT_WEIGHTS = {
    "ECONOMIC": {"cost": 1.0},
    "BALANCED": {"makespan": 0.167, "weighted_tardiness": 0.417, "setup": 0.417},
    "FAST": {"makespan": 1.0},
}

# Pesi con cui si costruiscono i piani in più della policy, in quest'ordine. Prima quelli usati fino
# al 16 dicembre 2026 (ECONOMIC_V1 = pochi setup, FAST_V1 = soprattutto makespan): toglierli
# peggiorerebbe il piano BALANCED (nella demo da 2 a 3 commesse in ritardo), perché il suo piano
# migliore veniva dalla policy costruita con quei pesi. Poi quelli nuovi.
POLICY_WEIGHTS = {
    "ECONOMIC_V1": {"makespan": 0.095, "weighted_tardiness": 0.238, "setup": 0.667},
    "BALANCED": VARIANT_WEIGHTS["BALANCED"],
    "FAST_V1": {"makespan": 0.667, "weighted_tardiness": 0.238, "setup": 0.095},
    "FAST": VARIANT_WEIGHTS["FAST"],
    "ECONOMIC": VARIANT_WEIGHTS["ECONOMIC"],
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
    return all(abs(float(a.get(k, 0.0)) - float(b.get(k, 0.0))) < 1e-6 for k in set(a) | set(b))


def rule_plans(inst: Instance) -> list[tuple[str, PlanResult]]:
    """I piani delle regole, nell'ordine di preferenza a parità di costo.

    Quelli della macchina meno cara solo se i pesi contano il costo in euro: altrimenti non
    servono e cambierebbero i piani delle richieste di sempre.
    """
    plans = [("EDD", run(inst, edd, "EDD"))] + [
        (f"ATC k={k:g}", run(inst, make_atc(k), "ATC")) for k in ATC_K_VALUES]
    if objective.weights(inst)["cost"] > 0:
        for tol in CHEAPEST_TOLERANCES_MIN:
            t = "∞" if tol is None else f"{tol}"
            plans.append((f"EDD economica t={t}", run(inst, make_cheapest("EDD", tolerance_min=tol), "EDD")))
            plans += [(f"ATC economica k={k:g} t={t}", run(inst, make_cheapest("ATC", k, tol), "ATC"))
                      for k in CHEAPEST_ATC_K]
    return plans


def choose(inst: Instance, make_policy: Callable[[], Rule] | None = None,
           deadline: float | None = None) -> Choice:
    """Il piano più economico secondo i pesi di ``inst`` tra policy (se c'è) e regole.

    ``deadline`` è un istante di ``time.perf_counter()``: oltre quello non si calcolano altri
    piani della policy con i pesi di ``POLICY_WEIGHTS``.
    """
    scale = objective.scales(inst)
    tried: list[tuple[str, PlanResult]] = []
    policy_ms, policy_error = 0.0, None
    if make_policy is not None:
        weights = [("POLICY", inst.objective_weights)] + [
            (f"POLICY@{v}", w) for v, w in POLICY_WEIGHTS.items()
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
        # a parità di costo composto vince il ritardo pesato più basso (per ECONOMIC e FAST, che
        # hanno una sola voce, molti piani pareggiano); a parità anche di quello, il primo provato
        if c is not None and (best is None or (c, res.kpis.weighted_tardiness)
                              < (best[2], best[1].kpis.weighted_tardiness)):
            best = (name, res, c)
    if best is None:
        # nessun piano ammissibile: il piano di EDD spiega perché (non quelli delle macchine economiche,
        # che possono fallire per la scelta della macchina e non per il problema)
        name, res = next((n, r) for n, r in tried if n == "EDD")
        return Choice(res, name, None, costs, policy_ms, policy_error)
    return Choice(best[1], best[0], best[2], costs, policy_ms, policy_error)
