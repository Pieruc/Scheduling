"""Caricamento di una policy M2 pubblicata, per il servizio del contratto B.

Il servizio (``dispatcher.service``) non importa ``m2``: legge il ``meta.json`` del modello
pubblicato, dove ``loader`` vale ``"m2.serving:load_policy"``, e chiama questa funzione. Così la
dipendenza resta da ``m2`` verso ``dispatcher`` (decisione K1), e un modello di tipo nuovo (la GNN)
porterà il suo caricatore.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from dispatcher.simulator import Rule

from .policy import rule_from_scorer
from .ranker import load, make_scorer
from .trace import traced_rule, tracer_from_env

LOADER = "m2.serving:load_policy"


@dataclass
class LoadedPolicy:
    version: str                     # es. "m2-lgbm-1.0.0", va in model_versions.policy
    kind: str
    make_rule: Callable[[], Rule]    # una Rule nuova per richiesta (la Rule ha uno stato)
    meta: dict


def load_policy(model_dir: Path) -> LoadedPolicy:
    booster, meta = load(model_dir)
    if not meta.get("version"):
        raise ValueError(f"{model_dir}: modello senza versione, pubblicalo con 'm2.ranker publish'")
    base = make_scorer(booster)
    lock = threading.Lock()          # il servizio risponde da più thread: una previsione per volta

    def scorer(rows: list[list[float]]) -> list[float]:
        with lock:
            return list(base(rows))

    tracer = tracer_from_env()            # FLOWSYNC_M2_TRACE: ogni decisione su file (m2.trace)
    if tracer is not None:
        return LoadedPolicy(meta["version"], meta.get("kind", "?"),
                            lambda: traced_rule(scorer, tracer, meta["version"]), meta)
    return LoadedPolicy(meta["version"], meta.get("kind", "?"), lambda: rule_from_scorer(scorer), meta)
