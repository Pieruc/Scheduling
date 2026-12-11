"""Tracciamento della policy M2 in esercizio: cosa riceve e cosa decide a ogni passo.

Con la variabile d'ambiente ``FLOWSYNC_M2_TRACE`` (percorso di un file) il servizio scrive, in
JSON Lines, un evento ``run`` ogni volta che la policy costruisce un piano (una per peso del
portafoglio) e un evento ``step`` per ogni decisione: i candidati con le 23 feature, il punteggio
dato dal modello e quello scelto. Senza la variabile non si scrive niente e il servizio è identico.

Il visore dal vivo è ``python -m m2.trace_view`` (vedi lì).
"""

from __future__ import annotations

import itertools
import json
import os
import threading
import time
from pathlib import Path
from typing import Sequence

from dispatcher.simulator import Candidate, Dispatcher, Rule

from .features import FEATURE_NAMES
from .policy import Scorer, rule_from_scorer

TRACE_ENV = "FLOWSYNC_M2_TRACE"


class Tracer:
    """Scrive gli eventi in un file JSON Lines; sicuro con più thread."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._runs = itertools.count(_last_run(self.path) + 1)    # dopo un riavvio si continua

    def write(self, event: dict) -> None:
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def next_run(self) -> int:
        with self._lock:
            return next(self._runs)


def _last_run(path: Path) -> int:
    """Numero dell'ultimo run già nel file (0 se il file non c'è)."""
    last = 0
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                if line.startswith('{"type":"run"'):
                    last = max(last, json.loads(line)["run"])
    return last


def _candidate(c: Candidate, row: list[float] | None, score: float | None) -> dict:
    return {
        "activity": c.activity_id, "job": c.job_id, "mode": c.mode_index,
        "resources": list(c.resource_ids), "start": c.start_min, "end": c.end_min,
        "duration": c.duration_min, "setup": c.setup_min,
        "features": None if row is None else [round(float(v), 4) for v in row],
        "score": None if score is None else round(float(score), 5),
    }


def traced_rule(scorer: Scorer, tracer: Tracer, version: str) -> Rule:
    """Come ``rule_from_scorer``, ma scrive ogni passo nel ``tracer``."""
    run = {"id": None}

    def on_step(disp: Dispatcher, cands: list[Candidate], rows: list[list[float]] | None,
                scores: Sequence[float] | None, chosen: int) -> None:
        inst = disp.instance
        if run["id"] is None:                 # il primo passo apre il run
            run["id"] = tracer.next_run()
            tracer.write({
                "type": "run", "run": run["id"], "ts": time.time(), "model": version,
                "request": inst.source.instance, "profile": inst.domain_profile,
                "weights": inst.objective_weights,
                "n_activities": len(inst.activities), "n_jobs": len(inst.jobs),
                "features": FEATURE_NAMES,
            })
        tracer.write({
            "type": "step", "run": run["id"], "ts": time.time(), "step": disp.step,
            "t": min(c.start_min for c in cands), "chosen": chosen,
            "candidates": [_candidate(c, None if rows is None else rows[i],
                                      None if scores is None else scores[i])
                           for i, c in enumerate(cands)],
        })

    return rule_from_scorer(scorer, on_step)


def tracer_from_env() -> Tracer | None:
    path = os.environ.get(TRACE_ENV)
    return Tracer(path) if path else None
