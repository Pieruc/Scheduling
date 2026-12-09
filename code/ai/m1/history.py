"""Feature di storia e di carico per M1, calcolate solo dal passato.

Per ogni osservazione, all'istante ``t`` in cui inizia il suo caso (quando il pianificatore
chiede la stima), e usando solo le osservazioni **dello stesso log finite prima di t**:

- ``hist_act_med``: mediana di ``log(1 + minuti)`` delle ultime ``N_ACT`` durate della stessa
  attività; ``hist_act_n`` quante sono (al massimo ``N_ACT``);
- ``hist_res_act_med``: lo stesso per la coppia attività e risorsa (ultime ``N_RES``);
- ``hist_all_med``: mediana delle ultime ``N_ALL`` durate del log, qualunque attività: segue i
  cambiamenti di ritmo dell'intero processo;
- ``open_cases``: casi del log iniziati e non ancora finiti a ``t`` (la coda complessiva);
- ``res_open``: osservazioni della stessa risorsa in corso a ``t`` (la coda della risorsa).

"Stesso log" vuol dire stessa organizzazione: per il comune 5 di BPI 2015 la storia è quella del
comune 5. All'inizio di un log la storia è vuota (mediane mancanti, conteggi 0) e il modello
deve ripiegare sulle altre feature: è lo stesso caso di un'organizzazione nuova in produzione.

In produzione le stesse grandezze si calcolano dalle durate reali registrate dal backend (vista
``v_activity_actuals``) e dallo stato dei lavori aperti.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict, deque
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from m1.logs import Observation

N_ACT = 50
N_RES = 20
N_ALL = 200


def _log1p(minutes: float) -> float:
    return float(np.log1p(max(minutes, 0.0)))


def add_history(obs: list["Observation"]) -> None:
    by_log: dict[str, list["Observation"]] = defaultdict(list)
    for o in obs:
        by_log[o.log].append(o)
    for items in by_log.values():
        _history(items)
        _load(items)


def _history(items: list["Observation"]) -> None:
    finished = sorted(items, key=lambda o: o.end)
    queries = sorted(items, key=lambda o: o.case_start)
    act: dict[str, deque] = defaultdict(lambda: deque(maxlen=N_ACT))
    res_act: dict[tuple[str, str], deque] = defaultdict(lambda: deque(maxlen=N_RES))
    every: deque = deque(maxlen=N_ALL)
    i = 0
    cache: dict[tuple[str, str], tuple] = {}  # valida finché non entra una nuova durata
    for q in queries:
        t = q.case_start
        while i < len(finished) and finished[i].end < t:
            f = finished[i]
            v = _log1p(f.duration_min)
            act[f.activity].append(v)
            res_act[(f.activity, f.resource)].append(v)
            every.append(v)
            i += 1
            cache = {}
        key = (q.activity, q.resource)
        if key not in cache:
            a = act.get(q.activity)
            ra = res_act.get(key) if q.resource else None
            cache[key] = (
                float(np.median(a)) if a else None,
                len(a) if a else 0,
                float(np.median(ra)) if ra else None,
                float(np.median(every)) if every else None,
            )
        q.hist_act_med, q.hist_act_n, q.hist_res_act_med, q.hist_all_med = cache[key]


def _load(items: list["Observation"]) -> None:
    cases: dict[str, list] = {}
    for o in items:
        c = cases.setdefault(o.case_id, [o.case_start, o.end])
        c[1] = max(c[1], o.end)
    starts = sorted(c[0] for c in cases.values())
    ends = sorted(c[1] for c in cases.values())
    res_starts: dict[str, list] = defaultdict(list)
    res_ends: dict[str, list] = defaultdict(list)
    for o in items:
        if o.resource:
            res_starts[o.resource].append(o.start)
            res_ends[o.resource].append(o.end)
    for r in res_starts:
        res_starts[r].sort()
        res_ends[r].sort()
    for o in items:
        t = o.case_start
        # iniziati prima di t e non ancora finiti a t (il caso stesso escluso)
        o.open_cases = max(0, bisect_left(starts, t) - bisect_right(ends, t))
        if o.resource:
            o.res_open = max(0, bisect_left(res_starts[o.resource], t)
                             - bisect_right(res_ends[o.resource], t))
