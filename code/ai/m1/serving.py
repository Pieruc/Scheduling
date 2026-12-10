"""M1 nel servizio del contratto B: pubblicazione e caricamento del modello di contesto.

Un modello M1 pubblicato è una cartella con un ``meta.json`` e una sottocartella per famiglia
(FACTORY, PA, SERVICES), ognuna un ``ContextModel`` salvato da ``m1.train``:

    <cartella>/meta.json         {"loader": "m1.serving:load_context", "version": ..., "families": [...]}
    <cartella>/FACTORY/          q10.txt, q50.txt, q90.txt, model.json
    ...

Il servizio (``dispatcher.service``) non importa ``m1``: legge ``loader`` da ``meta.json`` e chiama
``load_context`` (decisione K1), come per la policy M2.

La stima riguarda solo i modi con ``duration_min`` nullo (contratto B.1: "null = da stimare").
La famiglia è il ``domain_profile`` della richiesta; senza un modello per quel profilo il
servizio ripiega sulla stima di default. Le feature vengono dalla ProblemSpec:

- ``activity``: ``features.activity_type`` (o ``features.activity``) dell'attività;
- ``resource``: la risorsa del modo, quindi ogni modo ha la sua stima;
- ``category``: ``features.category`` o ``features.material``; ``variant``: ``features.variant``;
- ``quantity``: ``features.quantity`` o ``features.batch_size``;
- ``position`` e ``repeat``: ordine dell'attività nel suo job secondo le precedenze, e quante
  attività dello stesso tipo la precedono;
- ``case_start``: inizio dell'orizzonte più il rilascio del job;
- storia e carico (``hist_*``, ``open_cases``, ``res_open``): da ``features``, se il backend li
  calcola dalle durate reali; altrimenti mancano e la stima resta possibile ma meno precisa.

Uso da riga di comando (pubblicazione):
    python -m m1.serving publish --models <cartella modelli> --model-version v2 --out <cartella>
        --version m1-context-2.0.0
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .model import HISTORY, ContextModel, Estimate

LOADER = "m1.serving:load_context"
FAMILIES = ("FACTORY", "PA", "SERVICES")


def _job_order(activities: list[Any], precedences: list[Any]) -> dict[str, int]:
    """Posizione di ogni attività nel suo job: ordine topologico (stabile rispetto alla
    ProblemSpec) delle precedenze interne al job."""
    by_job: dict[str, list[str]] = defaultdict(list)
    job_of = {}
    for a in activities:
        by_job[a.job_id].append(a.id)
        job_of[a.id] = a.job_id
    succ: dict[str, list[str]] = defaultdict(list)
    indeg: dict[str, int] = defaultdict(int)
    for p in precedences:
        if job_of.get(p.from_) is not None and job_of.get(p.from_) == job_of.get(p.to):
            succ[p.from_].append(p.to)
            indeg[p.to] += 1
    pos: dict[str, int] = {}
    for ids in by_job.values():
        rank = {aid: i for i, aid in enumerate(ids)}
        ready = deque(sorted((aid for aid in ids if indeg[aid] == 0), key=rank.get))
        order = []
        while ready:
            aid = ready.popleft()
            order.append(aid)
            for nxt in sorted(succ[aid], key=rank.get):
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    ready.append(nxt)
        order += [aid for aid in ids if aid not in set(order)]  # cicli: li segnala la validazione
        pos.update({aid: i for i, aid in enumerate(order)})
    return pos


def feature_rows(spec: Any) -> list[tuple[str, int, dict[str, Any]]]:
    """Una riga di feature per ogni modo senza durata: (id attività, indice del modo, riga)."""
    pos = _job_order(spec.activities, spec.precedences)
    release = {j.id: j.release_min for j in spec.jobs}
    try:
        start = datetime.fromisoformat(spec.horizon.start)
    except (AttributeError, TypeError, ValueError):
        start = None
    seen: dict[tuple[str, str], int] = defaultdict(int)
    out = []
    for a in sorted(spec.activities, key=lambda a: (a.job_id, pos.get(a.id, 0))):
        f = a.features or {}
        kind = str(f.get("activity_type") or f.get("activity") or "")
        repeat = seen[(a.job_id, kind)] if kind else 0
        if kind:
            seen[(a.job_id, kind)] += 1
        case_start = (start + timedelta(minutes=release.get(a.job_id, 0))).isoformat() if start else None
        base = {
            "activity": kind,
            "category": f.get("category") or f.get("material") or "",
            "variant": f.get("variant") or "",
            "quantity": f.get("quantity", f.get("batch_size")),
            "position": pos.get(a.id, 0),
            "repeat": repeat,
            "case_start": case_start,
            **{h: f.get(h) for h in HISTORY},
        }
        for idx, mode in enumerate(a.modes):
            if mode.duration_min is None:
                out.append((a.id, idx, dict(base, resource=mode.resource_ids[0] if mode.resource_ids else "")))
    return out


@dataclass
class LoadedContext:
    version: str                         # es. "m1-context-2.0.0", va in model_versions.context
    models: dict[str, ContextModel]      # famiglia -> modello
    meta: dict

    def __post_init__(self) -> None:
        self._lock = threading.Lock()    # il servizio risponde da più thread

    def estimate(self, spec: Any) -> dict[tuple[str, int], Estimate] | None:
        """Stime per i modi senza durata, o None se non c'è un modello per il profilo."""
        model = self.models.get((spec.domain_profile or "").upper())
        if model is None:
            return None
        rows = feature_rows(spec)
        if not rows:
            return {}
        with self._lock:
            est = model.estimate([r for _, _, r in rows])
        return {(aid, idx): e for (aid, idx, _), e in zip(rows, est)}


def load_context(model_dir: Path) -> LoadedContext:
    model_dir = Path(model_dir)
    meta = json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))
    if not meta.get("version"):
        raise ValueError(f"{model_dir}: modello senza versione, pubblicalo con 'm1.serving publish'")
    models = {fam: ContextModel.load(model_dir / fam) for fam in meta.get("families", [])}
    if not models:
        raise ValueError(f"{model_dir}: nessuna famiglia nel modello pubblicato")
    return LoadedContext(meta["version"], models, meta)


def publish(models: Path, model_version: str, out: Path, version: str,
            families: tuple[str, ...] = FAMILIES) -> dict:
    """Copia i modelli ``<models>/<FAMIGLIA>/<model_version>`` in ``out`` e scrive ``meta.json``."""
    out.mkdir(parents=True, exist_ok=True)
    published, metrics = [], {}
    for fam in families:
        src = models / fam / model_version
        if not (src / "model.json").exists():
            print(f"manca {src}: famiglia {fam} saltata", file=sys.stderr)
            continue
        dst = out / fam
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        m = json.loads((src / "model.json").read_text(encoding="utf-8"))
        val = m.get("metrics", {}).get("val", {})
        metrics[fam] = {k: val[k] for k in ("M1", "M1_rolling") if k in val}
        published.append(fam)
    meta = {"loader": LOADER, "version": version, "component": "CONTEXT", "kind": "lgbm-quantile",
            "families": published, "source": {"models": str(models), "model_version": model_version},
            "metrics_val": metrics}
    (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pubblica M1 per il servizio del contratto B")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish")
    p.add_argument("--models", type=Path, required=True, help="cartella dei modelli (m1.train --out)")
    p.add_argument("--model-version", required=True, help="versione di training, es. v2")
    p.add_argument("--out", type=Path, required=True, help="cartella del modello pubblicato")
    p.add_argument("--version", required=True, help="versione pubblicata, es. m1-context-2.0.0")
    args = ap.parse_args(argv)
    meta = publish(args.models, args.model_version, args.out, args.version)
    print(json.dumps({k: meta[k] for k in ("version", "families")}, ensure_ascii=False))
    return 0 if meta["families"] else 1


if __name__ == "__main__":
    sys.exit(main())
