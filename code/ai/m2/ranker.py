"""Pilota della policy M2: ranker LightGBM (LambdaMART) sul dataset per imitazione.

Ogni passo del Dispatcher è una query di ranking: i candidati sono i documenti, quello del teacher
ha etichetta 1 (decisioni S1–S2). LightGBM ``lambdarank`` impara a mettere in cima il candidato
del teacher usando le 23 feature di ``features.py``. È la baseline e la rete di sicurezza della
policy a grafo (GNN): se la GNN non la batte, in esercizio va questo modello.

Il training si ferma quando l'NDCG@1 su val (quota di passi col candidato del teacher in cima)
smette di salire. Ma la scelta tra configurazioni si fa sul costo dei piani costruiti su val
(``m2.evaluate``), non sull'NDCG (decisioni V1, V4): per questo c'è il comando ``sweep``.

Un modello salvato è una cartella con ``model.txt`` (LightGBM) e ``meta.json`` (versione,
parametri, dataset, feature, metriche). Al caricamento le feature salvate devono coincidere con
``FEATURE_NAMES``: un modello addestrato su feature diverse viene rifiutato.

Uso da riga di comando (da ``code/ai``):
    python -m m2.ranker train --out ../../dati/modelli/m2-lgbm/pilota
        [--dataset ../../dati/datasets/v1] [--num-leaves 31] [--learning-rate 0.05]
        [--min-data-in-leaf 50] [--feature-fraction 0.9] [--rounds 2000] [--patience 100]
    python -m m2.ranker sweep --out ../../dati/modelli/m2-lgbm/sweep [--dataset ...]
    python -m m2.ranker publish --model <cartella> --version 1.0.0 --eval <riassunto test.json>
        [--out ../../dati/modelli/pubblicati] [--status CANDIDATE|ACTIVE]

``publish`` prepara un modello per il servizio: copia ``model.txt``, aggiunge a ``meta.json`` la
versione e il caricatore (``m2.serving:load_policy``) e scrive il record del contratto C
(``model_version.json``) con l'INSERT per la tabella ``model_version`` del backend
(``model_version.sql``). Il servizio lo usa con ``FLOWSYNC_POLICY_MODEL=<cartella pubblicata>``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import lightgbm as lgb
import numpy as np

from .features import FEATURE_NAMES
from .policy import Scorer

MODEL_FILE = "model.txt"
META_FILE = "meta.json"

# Parametri di partenza; quelli scelti per il pilota sono nelle decisioni (docs/decisioni.md).
DEFAULT_PARAMS = {
    "objective": "lambdarank",
    "metric": "ndcg",
    "ndcg_eval_at": [1],
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_data_in_leaf": 50,
    "feature_fraction": 0.9,
    "bagging_fraction": 1.0,
    "lambda_l2": 1.0,
    "seed": 0,
    "deterministic": True,
    "force_row_wise": True,
    "num_threads": 0,
    "verbosity": -1,
}

# Griglia del comando sweep: poche combinazioni, il pilota deve rispondere in fretta.
SWEEP_GRID = {
    "learning_rate": [0.02, 0.05, 0.1],
    "num_leaves": [15, 31, 63],
    "min_data_in_leaf": [20, 100],
}


@dataclass
class RankData:
    """Un file del dataset in forma di matrici: righe = candidati, ``groups`` = candidati per passo."""
    X: np.ndarray
    y: np.ndarray
    groups: np.ndarray
    instances: list[str]          # istanza di ogni passo, nell'ordine dei gruppi

    @property
    def n_groups(self) -> int:
        return len(self.groups)


def load_split(csv_path: Path) -> RankData:
    """Legge un CSV del dataset. Le righe di uno stesso passo sono consecutive (dataset.py)."""
    feats, labels, groups, instances = [], [], [], []
    current = None
    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        cols = [header.index(n) for n in FEATURE_NAMES]
        i_inst, i_step, i_label = (header.index(n) for n in ("instance", "step", "label"))
        for row in reader:
            g = (row[i_inst], row[i_step])
            if g != current:
                groups.append(0)
                instances.append(row[i_inst])
                current = g
            groups[-1] += 1
            feats.append([float(row[c]) for c in cols])
            labels.append(int(row[i_label]))
    return RankData(np.asarray(feats, dtype=np.float64), np.asarray(labels, dtype=np.int32),
                    np.asarray(groups, dtype=np.int64), instances)


def top1(scores: np.ndarray, data: RankData) -> float:
    """Quota di passi in cui il candidato col punteggio più alto è quello del teacher.

    A parità vince il primo candidato, come in ``policy.argmax``.
    """
    hits, start = 0, 0
    for size in data.groups:
        hits += data.y[start + int(np.argmax(scores[start:start + size]))] == 1
        start += size
    return hits / data.n_groups if data.n_groups else 0.0


def train(train_data: RankData, val_data: RankData, params: dict | None = None,
          rounds: int = 2000, patience: int = 100, log_every: int = 0) -> lgb.Booster:
    """Addestra il ranker; si ferma quando l'NDCG@1 su val non sale per ``patience`` giri."""
    p = {**DEFAULT_PARAMS, **(params or {})}
    dtrain = lgb.Dataset(train_data.X, train_data.y, group=train_data.groups,
                         feature_name=FEATURE_NAMES, free_raw_data=False)
    dval = lgb.Dataset(val_data.X, val_data.y, group=val_data.groups, reference=dtrain)
    callbacks = [lgb.early_stopping(patience, first_metric_only=True, verbose=False)]
    if log_every:
        callbacks.append(lgb.log_evaluation(log_every))
    return lgb.train(p, dtrain, num_boost_round=rounds, valid_sets=[dval], valid_names=["val"],
                     callbacks=callbacks)


def make_scorer(booster: lgb.Booster) -> Scorer:
    """Scorer per ``policy.rule_from_scorer``: un punteggio per candidato.

    Un thread solo: a ogni passo ci sono pochi candidati e più thread costano più del calcolo.
    """
    def score(rows: list[list[float]]) -> list[float]:
        return booster.predict(np.asarray(rows, dtype=np.float64), num_threads=1).tolist()
    return score


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save(booster: lgb.Booster, out: Path, meta: dict) -> dict:
    """Scrive ``model.txt`` e ``meta.json`` in ``out``; restituisce il meta completo."""
    out.mkdir(parents=True, exist_ok=True)
    model_path = out / MODEL_FILE
    booster.save_model(str(model_path), num_iteration=booster.best_iteration or None)
    full = {"format": "1.0", "kind": "m2-lgbm-ranker", "features": FEATURE_NAMES,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "lightgbm": lgb.__version__, "best_iteration": booster.best_iteration,
            "model_sha256": _sha256(model_path), **meta}
    (out / META_FILE).write_text(json.dumps(full, indent=2, ensure_ascii=False), encoding="utf-8")
    return full


def load(model_dir: Path) -> tuple[lgb.Booster, dict]:
    """Carica un modello salvato; rifiuta modelli con feature diverse da quelle attuali."""
    meta = json.loads((model_dir / META_FILE).read_text(encoding="utf-8"))
    if meta.get("features") != FEATURE_NAMES:
        raise ValueError(f"{model_dir}: il modello usa feature diverse da features.FEATURE_NAMES")
    booster = lgb.Booster(model_file=str(model_dir / MODEL_FILE))
    return booster, meta


def importance(booster: lgb.Booster) -> list[tuple[str, float]]:
    """Importanza delle feature (guadagno totale), in ordine decrescente."""
    gain = booster.feature_importance(importance_type="gain")
    total = float(gain.sum()) or 1.0
    return sorted(((n, g / total) for n, g in zip(booster.feature_name(), gain)),
                  key=lambda x: -x[1])


# ------------------------------------------------------------------------- CLI

def _dataset_meta(dataset: Path) -> dict:
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
    return {"dataset_version": manifest["version"], "dataset_dir": dataset.as_posix(),
            "dataset_sha256": {s: manifest["stats"][s]["sha256"] for s in ("train", "val")}}


def fit_and_save(dataset: Path, out: Path, params: dict, rounds: int, patience: int,
                 data: tuple[RankData, RankData] | None = None, log_every: int = 0) -> dict:
    """Addestra, misura su val (NDCG@1 = top-1) e salva. Restituisce il meta."""
    tr, va = data or (load_split(dataset / "train.csv"), load_split(dataset / "val.csv"))
    booster = train(tr, va, params, rounds, patience, log_every)
    scores = booster.predict(va.X, num_iteration=booster.best_iteration or None)
    meta = {**_dataset_meta(dataset), "params": {**DEFAULT_PARAMS, **params},
            "rounds": rounds, "patience": patience,
            "val": {"top1": round(top1(scores, va), 4), "groups": va.n_groups},
            "importance": [[n, round(v, 4)] for n, v in importance(booster)]}
    return save(booster, out, meta)


def _cmd_train(args) -> int:
    params = {"num_leaves": args.num_leaves, "learning_rate": args.learning_rate,
              "min_data_in_leaf": args.min_data_in_leaf, "feature_fraction": args.feature_fraction}
    meta = fit_and_save(args.dataset, args.out, params, args.rounds, args.patience,
                        log_every=args.log_every)
    print(f"Modello in {args.out}: {meta['best_iteration']} alberi, "
          f"top-1 su val {meta['val']['top1']:.1%}")
    print("Feature più importanti: " + ", ".join(f"{n} {v:.0%}" for n, v in meta["importance"][:8]))
    return 0


def _cmd_sweep(args) -> int:
    from .evaluate import load_cases, evaluate, summarize
    from .policy import rule_from_scorer

    tr, va = load_split(args.dataset / "train.csv"), load_split(args.dataset / "val.csv")
    cases = load_cases(args.instances, args.dataset / "manifest.json", "val")
    keys = list(SWEEP_GRID)
    results = []
    for values in itertools.product(*(SWEEP_GRID[k] for k in keys)):
        params = dict(zip(keys, values))
        short = {"learning_rate": "lr", "num_leaves": "nl", "min_data_in_leaf": "md"}
        name = "-".join(f"{short.get(k, k)}{v}" for k, v in params.items())
        out = args.out / name
        meta = fit_and_save(args.dataset, out, params, args.rounds, args.patience, (tr, va))
        booster, _ = load(out)
        rows = evaluate(cases, {name: lambda b=booster: rule_from_scorer(make_scorer(b))})
        m = summarize(rows)[name]["ALL"]
        results.append({"name": name, "params": params, "trees": meta["best_iteration"],
                        "top1": meta["val"]["top1"], **{k: m[k] for k in (
                            "infeasible", "gap_vs_best_rule", "median_gap_vs_best_rule",
                            "win_rate_vs_best_rule", "gap_vs_atc", "gap_vs_replay",
                            "avg_inference_ms")}})
        r = results[-1]
        print(f"{name:<20} alberi {r['trees']:>4}  top-1 {r['top1']:.1%}  "
              f"vs migl. regola {r['gap_vs_best_rule']:+.1%}  vince {r['win_rate_vs_best_rule']:.0%}"
              f"  vs ATC {r['gap_vs_atc']:+.1%}  ms {r['avg_inference_ms']:.0f}", file=sys.stderr)
    # migliore: costo rispetto alla migliore regola su val, poi quota di vittorie
    best = min(results, key=lambda r: (r["infeasible"], r["gap_vs_best_rule"],
                                       -r["win_rate_vs_best_rule"]))
    report = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "dataset": args.dataset.as_posix(), "split": "val", "grid": SWEEP_GRID,
              "results": results, "best": best["name"]}
    (args.out / "sweep.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    print(f"Migliore su val: {best['name']} ({args.out / best['name']})")
    return 0


CONTRACT_METRICS = ("gap_vs_cp_sat", "win_rate_vs_atc", "win_rate_vs_edd", "avg_inference_ms",
                    "gap_vs_best_rule", "win_rate_vs_best_rule", "gap_vs_atc", "gap_vs_edd")


def _sql_str(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "''") + "'"


def _data_uri(path: Path) -> str:
    """Percorso relativo alla cartella ``dati/`` se ci sta dentro (come nel contratto C), se no assoluto."""
    full = path.resolve()
    for parent in full.parents:
        if parent.name == "dati":
            return full.relative_to(parent).as_posix()
    return full.as_posix()


def publish(model_dir: Path, version: str, evaluation: Path, out_root: Path,
            status: str = "CANDIDATE") -> Path:
    """Cartella pubblicata ``<out_root>/m2-lgbm-<version>`` col modello e il record del contratto C."""
    import shutil

    from dispatcher.schema import SPEC_VERSION
    from .serving import LOADER

    booster, meta = load(model_dir)          # controlla anche le feature
    report = json.loads(evaluation.read_text(encoding="utf-8"))
    key = f"LGBM:{model_dir.name}"
    if key not in report.get("policies", {}):
        raise ValueError(f"{evaluation}: nessuna valutazione di {key}")
    overall = report["policies"][key]["ALL"]
    metrics = {k: overall.get(k) for k in CONTRACT_METRICS}
    metrics["evaluation_split"] = report.get("split")
    metrics["evaluation_instances"] = report.get("instances")
    # contratto C: ACTIVE solo se la valutazione non è peggiore di ATC ed EDD
    if status == "ACTIVE" and not (overall["gap_vs_atc"] <= 0 and overall["gap_vs_edd"] <= 0):
        raise ValueError("ACTIVE richiede un modello non peggiore di ATC ed EDD nella valutazione")

    full_version = f"m2-lgbm-{version}"
    out = out_root / full_version
    if out.exists():
        raise FileExistsError(f"{out} esiste già: una versione pubblicata non si sovrascrive")
    out.mkdir(parents=True)
    shutil.copyfile(model_dir / MODEL_FILE, out / MODEL_FILE)
    published = datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta = {**meta, "version": full_version, "loader": LOADER, "source_model": _data_uri(model_dir),
            "published_at": published, "evaluation": metrics,
            "model_sha256": _sha256(out / MODEL_FILE)}
    (out / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    record = {"version": full_version, "component": "POLICY", "artifact_uri": _data_uri(out),
              "artifact_sha256": meta["model_sha256"], "dataset_version": meta["dataset_version"],
              "spec_versions_supported": [SPEC_VERSION], "metrics": metrics, "status": status,
              "published_at": published}
    (out / "model_version.json").write_text(json.dumps(record, indent=2, ensure_ascii=False),
                                            encoding="utf-8")
    sql = ["-- Registrazione della policy M2 nel database del backend (contratto C).",
           "-- Da eseguire sul database di FlowSync, per esempio con il client mysql del container."]
    if status == "ACTIVE":
        sql.append("UPDATE model_version SET status = 'RETIRED' "
                   "WHERE model_name = 'M2_POLICY' AND status = 'ACTIVE';")
    sql.append("INSERT INTO model_version (model_name, version, artifact_uri, dataset_version, "
               "spec_version, metrics, status, activated_at) VALUES ("
               f"'M2_POLICY', {_sql_str(full_version)}, {_sql_str(_data_uri(out))}, "
               f"{_sql_str(meta['dataset_version'])}, {_sql_str(SPEC_VERSION)}, "
               f"{_sql_str(json.dumps(metrics))}, {_sql_str(status)}, "
               f"{'NOW(6)' if status == 'ACTIVE' else 'NULL'});")
    (out / "model_version.sql").write_text("\n".join(sql) + "\n", encoding="utf-8")
    return out


def _cmd_publish(args) -> int:
    out = publish(args.model, args.version, args.eval, args.out, args.status)
    print(f"Pubblicato in {out}. Per il servizio: FLOWSYNC_POLICY_MODEL={out.resolve()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Ranker LightGBM per la policy M2")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("train", "sweep"):
        p = sub.add_parser(name)
        p.add_argument("--dataset", type=Path, default=Path("../../dati/datasets/v1"))
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--rounds", type=int, default=2000)
        p.add_argument("--patience", type=int, default=100)
    t = sub.choices["train"]
    t.add_argument("--num-leaves", type=int, default=DEFAULT_PARAMS["num_leaves"])
    t.add_argument("--learning-rate", type=float, default=DEFAULT_PARAMS["learning_rate"])
    t.add_argument("--min-data-in-leaf", type=int, default=DEFAULT_PARAMS["min_data_in_leaf"])
    t.add_argument("--feature-fraction", type=float, default=DEFAULT_PARAMS["feature_fraction"])
    t.add_argument("--log-every", type=int, default=0, help="stampa l'NDCG ogni N alberi")
    sub.choices["sweep"].add_argument("--instances", type=Path,
                                      default=Path("../../dati/generated"))
    pub = sub.add_parser("publish")
    pub.add_argument("--model", type=Path, required=True, help="cartella del modello addestrato")
    pub.add_argument("--version", required=True, help="numero di versione, es. 1.0.0")
    pub.add_argument("--eval", type=Path, required=True,
                     help="JSON di m2.evaluate con la valutazione del modello (di solito su test)")
    pub.add_argument("--out", type=Path, default=Path("../../dati/modelli/pubblicati"))
    pub.add_argument("--status", choices=["CANDIDATE", "ACTIVE"], default="CANDIDATE")
    args = ap.parse_args(argv)
    commands = {"train": _cmd_train, "sweep": _cmd_sweep, "publish": _cmd_publish}
    return commands[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
