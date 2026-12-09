"""Training e valutazione di M1, una famiglia di log alla volta (FACTORY, PA, SERVICES).

Passi:

1. fit dei tre regressori quantile LightGBM sullo split ``train``;
2. calibrazione conformale dell'intervallo sullo split ``calib``;
3. valutazione sullo split ``val``, confrontata con tre baseline senza modello, che sono quello
   che un pianificatore userebbe senza M1: i quantili storici di tutte le osservazioni
   (``global``), quelli per tipo di attività (``activity``) e quelli per attività e risorsa
   (``activity_resource``, con ripiego sull'attività se ci sono meno di 5 osservazioni).

Lo split ``test`` (Road Traffic Fines) si usa una sola volta, alla fine del progetto, con
``--final-test``.

Metriche, in minuti:

- ``mae``: errore assoluto medio della mediana; ``mdae``: errore assoluto mediano;
- ``mdape``: errore percentuale mediano, solo sulle durate maggiori di zero;
- ``pinball``: perdita quantile media sui tre quantili (più bassa è meglio);
- ``coverage``: frazione di durate vere dentro l'intervallo (obiettivo: 1 - alpha);
- ``width``: ampiezza mediana dell'intervallo.

Per M1 le metriche sono date tre volte: ``M1`` con il margine calcolato su ``calib``,
``M1_uncalibrated`` senza margine, ``M1_rolling`` con il margine ricalcolato ogni giorno sulle
durate finite negli ultimi 30 giorni, come farebbe il servizio con la ricalibrazione periodica.

Uso da riga di comando:
    python -m m1.train --data <cartella osservazioni> --family FACTORY --out <cartella modelli>
        --version v2 [--features full|base] [--alpha 0.2] [--drop resource] [--final-test]
        [--overwrite]

Risultato in <out>/<FAMIGLIA>/<versione>/: q10.txt, q50.txt, q90.txt (LightGBM) e model.json
con feature, categorie, margine conformale, parametri, dati usati e metriche.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from m1.logs import read_csv
from m1.model import (CATEGORICAL, NUMERIC, NUMERIC_BASE, QUANTILES, ContextModel, Encoder,
                      conformal_margin, from_log, to_log)

PARAMS = {
    "n_estimators": 500,
    "learning_rate": 0.03,
    "num_leaves": 31,
    "min_child_samples": 20,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.9,
    "random_state": 0,
    "deterministic": True,
    "force_row_wise": True,
    "verbose": -1,
}
MIN_GROUP = 5
WINDOW_DAYS = 30  # finestra della ricalibrazione mobile
MIN_WINDOW = 50   # osservazioni minime nella finestra, altrimenti resta il margine precedente
FEATURE_SETS = {"full": NUMERIC, "base": NUMERIC_BASE}


def fit_quantiles(X: np.ndarray, y: np.ndarray, params: Mapping[str, Any] | None = None) -> dict:
    import lightgbm as lgb

    p = dict(PARAMS, **(params or {}))
    cat = list(range(len(CATEGORICAL)))  # le categoriali sono sempre le prime colonne
    out = {}
    for a in QUANTILES:
        m = lgb.LGBMRegressor(objective="quantile", alpha=a, **p)
        m.fit(X, y, categorical_feature=cat)
        out[a] = m.booster_
    return out


# --- baseline --------------------------------------------------------------------------------

class GroupQuantiles:
    """Quantili storici del log della durata per gruppo, con ripiego su gruppi più grandi."""

    def __init__(self, rows: Sequence[Mapping[str, str]], keys: Sequence[Sequence[str]]):
        self.keys = [tuple(k) for k in keys]
        y = to_log([float(r["duration_min"]) for r in rows])
        self.global_q = np.quantile(y, QUANTILES)
        self.tables = []
        for k in self.keys:
            groups: dict[tuple, list[float]] = defaultdict(list)
            for r, v in zip(rows, y):
                groups[tuple(r.get(f, "") for f in k)].append(v)
            self.tables.append({g: np.quantile(v, QUANTILES) for g, v in groups.items()
                                if len(v) >= MIN_GROUP})

    def predict_log(self, rows: Sequence[Mapping[str, str]]):
        out = []
        for r in rows:
            q = self.global_q
            for k, table in zip(self.keys, self.tables):
                hit = table.get(tuple(r.get(f, "") for f in k))
                if hit is not None:
                    q = hit
                    break
            out.append(q)
        q = np.asarray(out).reshape(-1, 3)
        return q[:, 0], q[:, 1], q[:, 2]


def baselines(fit_rows) -> dict[str, GroupQuantiles]:
    return {
        "global": GroupQuantiles(fit_rows, []),
        "activity": GroupQuantiles(fit_rows, [["activity"]]),
        "activity_resource": GroupQuantiles(fit_rows, [["activity", "resource"], ["activity"]]),
    }


# --- metriche --------------------------------------------------------------------------------

def pinball(y: np.ndarray, q: np.ndarray, a: float) -> float:
    d = y - q
    return float(np.mean(np.maximum(a * d, (a - 1) * d)))


def metrics(y_min: np.ndarray, lo_log, mid_log, hi_log, raw_lo_log=None, raw_hi_log=None) -> dict:
    """Metriche in minuti. ``raw_*`` sono i quantili prima della calibrazione, per la pinball."""
    lo, mid, hi = from_log(lo_log), from_log(mid_log), from_log(hi_log)
    rlo = from_log(raw_lo_log) if raw_lo_log is not None else lo
    rhi = from_log(raw_hi_log) if raw_hi_log is not None else hi
    err = np.abs(mid - y_min)
    pos = y_min > 0
    return {
        "n": int(len(y_min)),
        "mae": round(float(err.mean()), 2),
        "mdae": round(float(np.median(err)), 2),
        "mdape": round(float(np.median(err[pos] / y_min[pos])), 4) if pos.any() else None,
        "pinball": round(float(np.mean([pinball(y_min, rlo, 0.1), pinball(y_min, mid, 0.5),
                                        pinball(y_min, rhi, 0.9)])), 2),
        "coverage": round(float(np.mean((y_min >= lo - 1e-9) & (y_min <= hi + 1e-9))), 4),
        "width": round(float(np.median(hi - lo)), 2),
    }


# --- ricalibrazione mobile -----------------------------------------------------------------------

def _time(value: str) -> float:
    return datetime.fromisoformat(value).timestamp()


def rolling_margins(model: ContextModel, history: Sequence[Mapping[str, str]],
                    rows: Sequence[Mapping[str, str]], alpha: float,
                    window_days: float = WINDOW_DAYS, min_n: int = MIN_WINDOW) -> np.ndarray:
    """Margine conformale per ogni riga di ``rows``, ricalcolato come farebbe il servizio:
    sulle osservazioni finite negli ultimi ``window_days`` giorni prima dell'inizio del caso
    (prese da ``history`` e da ``rows`` stesse, solo se già finite). Con meno di ``min_n``
    osservazioni nella finestra resta il margine di calibrazione del modello."""
    pool = list(history) + list(rows)
    lo, _, hi = model.predict_log(model.encoder.matrix(pool))
    scores = np.maximum(lo - to_log([float(r["duration_min"]) for r in pool]),
                        to_log([float(r["duration_min"]) for r in pool]) - hi)
    ends = np.array([_time(r["end"]) for r in pool])
    order = np.argsort(ends)
    ends, scores = ends[order], scores[order]
    out = np.empty(len(rows))
    cache: dict[str, float] = {}
    for i, r in enumerate(rows):
        day = r["case_start"][:10]
        if day not in cache:
            t = _time(r["case_start"])
            a, b = np.searchsorted(ends, [t - window_days * 86400, t])
            window = scores[a:b]
            if len(window) < min_n:
                cache[day] = model.margin
            else:
                n = len(window)
                level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
                cache[day] = float(np.quantile(window, level, method="higher"))
        out[i] = cache[day]
    return out


# --- training --------------------------------------------------------------------------------

def train(rows: Sequence[Mapping[str, str]], *, alpha: float = 0.2, family: str = "",
          version: str = "", params: Mapping[str, Any] | None = None,
          eval_splits: Sequence[str] = ("val",), data_info: Mapping[str, Any] | None = None,
          numeric: Sequence[str] = NUMERIC, rolling: bool = True) -> tuple[ContextModel, dict]:
    by_split: dict[str, list] = defaultdict(list)
    for r in rows:
        by_split[r["split"]].append(r)
    fit_rows, calib_rows = by_split["train"], by_split["calib"]
    if not fit_rows or not calib_rows:
        raise ValueError("servono osservazioni negli split train e calib")
    enc = Encoder.fit(fit_rows, list(numeric))

    def xy(rs):
        return enc.matrix(rs), to_log([float(r["duration_min"]) for r in rs])

    X, y = xy(fit_rows)
    boosters = fit_quantiles(X, y, params)
    model = ContextModel(boosters, enc, 0.0, {})
    Xc, yc = xy(calib_rows)
    lo, _, hi = model.predict_log(Xc)
    model.margin = conformal_margin(lo, hi, yc, alpha)

    base = baselines(fit_rows)
    base_margin = {}
    for name, b in base.items():
        blo, _, bhi = b.predict_log(calib_rows)
        base_margin[name] = conformal_margin(blo, bhi, yc, alpha)

    report: dict[str, Any] = {}
    for split in ["calib", *eval_splits]:
        rs = by_split.get(split, [])
        if not rs:
            continue
        Xs, ys = xy(rs)
        y_min = np.array([float(r["duration_min"]) for r in rs])
        rlo, mid, rhi = model.predict_log(Xs)
        lo, mid, hi = model.interval_log(Xs)
        entry = {"M1": metrics(y_min, lo, mid, hi, rlo, rhi),
                 "M1_uncalibrated": metrics(y_min, rlo, mid, rhi)}
        if rolling and split != "calib" and all(r.get("end") for r in rs):
            m = rolling_margins(model, calib_rows, rs, alpha)
            entry["M1_rolling"] = metrics(y_min, np.minimum(rlo - m, mid), mid,
                                          np.maximum(rhi + m, mid), rlo, rhi)
        for name, b in base.items():
            blo, bmid, bhi = b.predict_log(rs)
            m = base_margin[name]
            entry[f"baseline_{name}"] = metrics(y_min, np.minimum(blo - m, bmid), bmid,
                                                np.maximum(bhi + m, bmid), blo, bhi)
        report[split] = entry

    model.meta = {
        "component": "CONTEXT", "family": family, "version": version,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "alpha": alpha, "target": "log1p(duration_min)", "params": dict(PARAMS, **(params or {})),
        "recalibration": {"window_days": WINDOW_DAYS, "min_n": MIN_WINDOW},
        "rows": {s: len(v) for s, v in sorted(by_split.items())},
        "kinds": sorted({r.get("kind", "") for r in fit_rows}),
        "data": dict(data_info or {}), "metrics": report,
        "importance_gain": {f: round(float(v), 1) for f, v in zip(
            enc.features, boosters[0.5].feature_importance(importance_type="gain"))},
    }
    return model, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Addestra e valuta M1 su una famiglia di log")
    ap.add_argument("--data", type=Path, required=True, help="cartella delle osservazioni (m1.logs)")
    ap.add_argument("--family", required=True, help="FACTORY, PA o SERVICES")
    ap.add_argument("--out", type=Path, required=True, help="cartella dei modelli")
    ap.add_argument("--version", required=True, help="versione, es. v1")
    ap.add_argument("--alpha", type=float, default=0.2, help="1 - copertura voluta (default 0.2)")
    ap.add_argument("--final-test", action="store_true",
                    help="valuta anche sullo split test: da usare una sola volta")
    ap.add_argument("--features", choices=sorted(FEATURE_SETS), default="full",
                    help="full: anche storia e carico (default); base: quelle della v1")
    ap.add_argument("--drop", nargs="+", default=[], choices=CATEGORICAL,
                    help="feature categoriali da ignorare (es. resource per la PA)")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)

    target = args.out / args.family / args.version
    if target.exists() and not args.overwrite:
        print(f"{target} esiste già (usa --overwrite)", file=sys.stderr)
        return 1
    manifest = json.loads((args.data / "manifest.json").read_text(encoding="utf-8"))
    fam = manifest["families"][args.family]
    rows = [r for r in read_csv(args.data / fam["file"])
            if r["split"] != "test" or args.final_test]
    for r in rows:
        for f in args.drop:
            r[f] = ""
    splits = ("val", "test") if args.final_test else ("val",)
    model, report = train(rows, alpha=args.alpha, family=args.family, version=args.version,
                          eval_splits=splits, numeric=FEATURE_SETS[args.features],
                          data_info={"file": fam["file"], "sha256": fam["sha256"],
                                     "dropped_features": args.drop,
                                     "feature_set": args.features})
    model.save(target)
    for split, entry in report.items():
        print(f"== {args.family} {split}")
        for name, m in entry.items():
            print(f"  {name:28s} " + "  ".join(f"{k}={v}" for k, v in m.items()))
    print(f"modello salvato in {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
