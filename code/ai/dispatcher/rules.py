"""Regole di dispatching di riferimento: EDD e ATC, più la regola del piano più economico.

EDD e ATC sono le baseline che il modello deve battere (contratto C: una versione diventa
ACTIVE solo se non è peggiore di ATC/EDD) e l'ultimo anello del fallback.
Entrambe scelgono tra i candidati proposti dal Dispatcher; a parità di priorità
vince il candidato che finisce prima, poi l'ordine dell'istanza.

``make_cheapest`` serve solo quando l'obiettivo contiene il costo in euro (portafoglio).
"""

from __future__ import annotations

import math

from . import objective
from .simulator import Candidate, Dispatcher, Rule, run
from .plan import PlanResult
from .schema import Instance


def edd(disp: Dispatcher, cands: list[Candidate]) -> Candidate:
    """Earliest Due Date: prima il job con la due date più vicina.

    Senza due date (benchmark classici) diventa "prima chi finisce prima".
    """
    def key(c: Candidate):
        due = disp.job(c.job_id).due_min
        return (math.inf if due is None else due, c.end_min,
                disp.order(c.activity_id), c.mode_index)
    return min(cands, key=key)


def atc_index(disp: Dispatcher, c: Candidate, k: float, p_mean: float) -> float:
    """Indice ATC: (w / p) * exp(-slack / (k * p_medio)).

    slack = due - (fine del candidato + lavoro minimo che resta nel job),
    troncato a 0. Senza due date lo slack vale 0 e la regola diventa WSPT
    (peso / durata).
    """
    job = disp.job(c.job_id)
    p = max(c.duration_min, 1)
    if job.due_min is None:
        slack = 0.0
    else:
        slack = max(job.due_min - c.end_min - disp.work_after(c.activity_id), 0)
    return job.weight / p * math.exp(-slack / (k * p_mean))


def _earliest_completion(cands: list[Candidate]) -> dict[str, Candidate]:
    """Per ogni attività, il candidato (modo) che finisce prima."""
    best: dict[str, Candidate] = {}
    for c in cands:
        cur = best.get(c.activity_id)
        if cur is None or (c.end_min, c.mode_index) < (cur.end_min, cur.mode_index):
            best[c.activity_id] = c
    return best


def make_atc(k: float = 2.0) -> Rule:
    """Apparent Tardiness Cost. ``k`` regola quanto conta l'urgenza: valori
    bassi favoriscono i job vicini alla scadenza, valori alti la durata breve.

    La regola sceglie l'attività; il modo è quello che finisce prima. L'indice
    si calcola sul modo che finisce prima di ogni attività: confrontare tutti i
    modi tra loro premierebbe quelli che finiscono più tardi (margine nullo,
    quindi indice di urgenza massimo).
    """
    if k <= 0:
        raise ValueError("k deve essere positivo")

    def atc(disp: Dispatcher, cands: list[Candidate]) -> Candidate:
        p_mean = disp.mean_remaining_duration()
        best = _earliest_completion(cands).values()
        return min(best, key=lambda c: (-atc_index(disp, c, k, p_mean), c.end_min,
                                        disp.order(c.activity_id), c.mode_index))
    return atc


atc = make_atc()


def make_cheapest(order: str = "EDD", k: float = 2.0, tolerance_min: int | None = None) -> Rule:
    """Piano economico in euro: ogni attività sul modo meno caro (durata * costo orario) tra quelli
    che non finiscono più di ``tolerance_min`` minuti dopo il modo che finisce prima.

    Con ``tolerance_min = None`` ogni attività va sul suo modo meno caro in assoluto: il piano costa
    ``objective.min_cost``, il minimo possibile, ma la macchina economica può non bastare e il piano
    uscire dall'orizzonte (INFEASIBLE). Con una tolleranza la regola cede la macchina meno cara
    quando farebbe aspettare troppo: il portafoglio prova più tolleranze e tiene il piano
    ammissibile che costa meno. Il costo non dipende dall'ordine (i setup non costano); l'ordine
    decide tempi e ritardi: tra le attività, ciascuna col suo modo scelto, si tengono quelle che
    iniziano prima della fine più anticipata (come i candidati attivi del Dispatcher) e si sceglie
    con EDD o con l'indice ATC (``order``). La regola guarda tutti i candidati, non solo quelli
    attivi, perché il modo meno caro può iniziare dopo gli altri.
    """
    if order not in ("EDD", "ATC"):
        raise ValueError("order deve essere EDD o ATC")
    if k <= 0:
        raise ValueError("k deve essere positivo")
    if tolerance_min is not None and tolerance_min < 0:
        raise ValueError("tolerance_min non può essere negativa")
    cache: dict[int, dict[str, float]] = {}

    def cheapest(disp: Dispatcher, cands: list[Candidate]) -> Candidate:
        rate = cache.get(id(disp.instance))
        if rate is None:
            cache.clear()
            rate = cache[id(disp.instance)] = objective.rates(disp.instance)
        by_activity: dict[str, list[Candidate]] = {}
        for c in disp.candidates(active_only=False):
            by_activity.setdefault(c.activity_id, []).append(c)
        pool = []
        for options in by_activity.values():
            first = min(c.end_min for c in options)
            allowed = [c for c in options if tolerance_min is None or c.end_min <= first + tolerance_min]
            pool.append(min(allowed, key=lambda c: (
                round(objective.mode_cost(rate, c.resource_ids, c.duration_min), 6), c.end_min, c.mode_index)))
        cutoff = min(c.end_min for c in pool)
        pool = [c for c in pool if c.start_min < cutoff or c.end_min == cutoff]
        if order == "EDD":
            return edd(disp, pool)
        p_mean = disp.mean_remaining_duration()
        return min(pool, key=lambda c: (-atc_index(disp, c, k, p_mean), c.end_min,
                                        disp.order(c.activity_id), c.mode_index))
    return cheapest


def solve_edd(inst: Instance) -> PlanResult:
    return run(inst, edd, "EDD")


def solve_atc(inst: Instance, k: float = 2.0) -> PlanResult:
    return run(inst, make_atc(k), "ATC")


RULES = {"EDD": solve_edd, "ATC": solve_atc}
