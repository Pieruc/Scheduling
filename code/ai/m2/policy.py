"""Dalla policy appresa a una regola del Dispatcher.

Una policy M2 è uno *scorer*: riceve le feature dei candidati di un passo (una riga per candidato,
nell'ordine di ``features.FEATURE_NAMES``) e restituisce un punteggio per candidato, più alto =
migliore. ``rule_from_scorer`` la trasforma in una ``Rule`` del Dispatcher: calcola le feature con
``features.candidate_features``, la stessa funzione del Dataset Builder, e sceglie il candidato col
punteggio più alto. A parità vince il primo candidato nell'ordine del Dispatcher, così il risultato
è deterministico.
"""

from __future__ import annotations

import random
from typing import Callable, Sequence

from dispatcher.schema import Instance
from dispatcher.simulator import Candidate, Dispatcher, Rule

from .features import FeatureContext, candidate_features

Scorer = Callable[[list[list[float]]], Sequence[float]]
# Chiamata a ogni passo: dispatcher, candidati, feature, punteggi, indice scelto. Con un solo
# candidato feature e punteggi sono None (lo scorer non viene chiamato). Serve al tracciamento.
OnStep = Callable[[Dispatcher, list[Candidate], "list[list[float]] | None", "Sequence[float] | None", int], None]


def argmax(scores: Sequence[float]) -> int:
    """Indice del punteggio più alto; a parità il primo."""
    best = 0
    for i in range(1, len(scores)):
        if scores[i] > scores[best]:
            best = i
    return best


def rule_from_scorer(scorer: Scorer, on_step: OnStep | None = None) -> Rule:
    """Una ``Rule`` che sceglie il candidato col punteggio più alto secondo ``scorer``.

    Con un solo candidato non c'è scelta e lo scorer non viene chiamato. Il contesto delle feature
    (dati dell'istanza calcolati una volta) si ricalcola quando cambia l'istanza.
    """
    state: dict[str, Instance | FeatureContext | None] = {"inst": None, "ctx": None}

    def rule(disp: Dispatcher, cands: list[Candidate]) -> Candidate:
        if len(cands) == 1:
            if on_step is not None:
                on_step(disp, cands, None, None, 0)
            return cands[0]
        if state["inst"] is not disp.instance:
            state["inst"], state["ctx"] = disp.instance, FeatureContext(disp.instance)
        rows = candidate_features(disp, cands, state["ctx"])
        scores = scorer(rows)
        if len(scores) != len(cands):
            raise ValueError(f"lo scorer ha dato {len(scores)} punteggi per {len(cands)} candidati")
        best = argmax(scores)
        if on_step is not None:
            on_step(disp, cands, rows, scores, best)
        return cands[best]

    return rule


def random_scorer(seed: int = 0) -> Scorer:
    """Punteggi casuali: il riferimento più basso per accuratezza e costo."""
    rng = random.Random(seed)
    return lambda rows: [rng.random() for _ in rows]
