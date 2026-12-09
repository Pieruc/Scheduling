"""Banco di valutazione della policy M2: quanto sono buoni i piani che costruisce.

La policy, una ``Rule`` del Dispatcher, costruisce il piano di ogni istanza di uno split del
dataset. Il piano si misura col costo composto (``dispatcher.objective``), lo stesso del teacher e
del servizio. Conta il costo del piano finito, non quante mosse del teacher la policy indovina: un
errore all'inizio può costare più di dieci errori alla fine.

Riferimenti calcolati sulle stesse istanze:

- EDD e ATC con k = 0,5 / 1 / 2 / 4;
- ``BEST_RULE``, la migliore tra queste regole: è il piano che il servizio restituisce oggi, quindi
  la soglia da battere;
- il teacher CP-SAT e il suo piano rigiocato nel Dispatcher (``teacher_cost`` e ``replay_cost``
  del manifest): il rigiocato è il massimo raggiungibile da un imitatore perfetto.

Metriche per profilo e in totale (con i nomi del contratto C dove esistono):

- ``gap_vs_<rif>``: media geometrica su istanze di costo policy / costo rif., meno 1; negativo =
  la policy costa meno. ``gap_vs_cp_sat`` è il confronto col teacher. La media geometrica e non
  quella aritmetica perché poche istanze col riferimento quasi a zero (teacher senza ritardo)
  dominerebbero la media aritmetica; ``median_gap_vs_<rif>`` è la mediana degli stessi rapporti;
- ``win_rate_vs_<rif>``: quota di istanze in cui la policy costa strettamente meno (differenza
  oltre ``TIE``); i pareggi sono in ``tie_rate_vs_<rif>``. Un piano non ammissibile della policy
  conta come sconfitta;
- ``avg_inference_ms``: tempo medio per costruire un piano (Dispatcher più policy).

``top1_accuracy`` misura invece su un CSV del dataset quante volte uno scorer mette in cima il
candidato del teacher: utile durante il training, secondaria rispetto al costo.

Uso da riga di comando (da ``code/ai``):
    python -m m2.evaluate --split test --policy ATC EDD RANDOM
        [--manifest ../../dati/datasets/v1/manifest.json] [--instances ../../dati/generated]
        [--model CARTELLA ...] [--atc-k 2] [--seed 0] [--limit N] [--accuracy] [--variants]
        [--portfolio] [--csv righe.csv] [--json riassunto.json]

``--portfolio`` valuta anche, per ogni policy che non è una regola, il piano che restituirebbe il
servizio: il più economico tra policy (pesi della richiesta e delle tre varianti) e regole
(``dispatcher.portfolio``, decisione P5). Compare come ``PORTFOLIO:<policy>``.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Callable

from dispatcher import objective
from dispatcher.portfolio import ATC_K_VALUES, VARIANT_WEIGHTS, choose
from dispatcher.rules import edd, make_atc
from dispatcher.schema import Instance
from dispatcher.simulator import Rule, run

from .dataset import iter_groups
from .policy import Scorer, argmax, random_scorer, rule_from_scorer

# ATC_K_VALUES e VARIANT_WEIGHTS vengono da dispatcher.portfolio: gli stessi del servizio.
# ATC "di serie": la baseline che il backend mostra accanto ai tre piani.
REFERENCE_ATC_K = 2.0
# Due costi che differiscono meno di così sono un pareggio (i costi sono arrotondati a 1e-6).
TIE = 1e-6

RULE_REFS = ["EDD"] + [f"ATC_k{k:g}" for k in ATC_K_VALUES]
ATC_REF = f"ATC_k{REFERENCE_ATC_K:g}"
# nome nelle metriche -> colonna del costo di riferimento
COMPARISONS = {"best_rule": "BEST_RULE", "atc": ATC_REF, "edd": "EDD",
               "cp_sat": "teacher", "replay": "replay"}
WIN_RATES = ("best_rule", "atc", "edd")


@dataclass
class Case:
    """Un'istanza da valutare, con i costi del teacher se il manifest li ha."""
    key: str
    profile: str | None
    split: str | None
    instance: Instance
    teacher_cost: float | None = None
    replay_cost: float | None = None


def load_cases(instances: Path, manifest: Path | None = None, split: str = "test",
               limit: int | None = None) -> list[Case]:
    """Istanze di uno split del manifest (``split="all"`` = tutte).

    Senza manifest si valutano tutte le istanze JSON della cartella, senza i costi del teacher.
    """
    cases = []
    if manifest is not None:
        entries = json.loads(manifest.read_text(encoding="utf-8"))["instances"]
        for e in entries:
            if split != "all" and e["split"] != split:
                continue
            path = instances / f"{e['key']}.json"
            if not path.exists():
                raise FileNotFoundError(f"{path}: istanza del manifest non trovata")
            inst = Instance.model_validate_json(path.read_text(encoding="utf-8"))
            cases.append(Case(e["key"], e.get("profile"), e["split"], inst,
                              e.get("teacher_cost"), e.get("replay_cost")))
    else:
        for path in sorted(instances.rglob("*.json")):
            inst = Instance.model_validate_json(path.read_text(encoding="utf-8"))
            key = path.relative_to(instances).with_suffix("").as_posix()
            cases.append(Case(key, inst.domain_profile, None, inst))
    cases.sort(key=lambda c: c.key)
    return cases[:limit] if limit is not None else cases


def plan_cost(inst: Instance, rule: Rule, solver: str,
              scale: dict[str, float] | None = None) -> tuple[str, float | None, float]:
    """Costruisce il piano con ``rule``: (stato, costo composto o None, millisecondi)."""
    t0 = perf_counter()
    res = run(inst, rule, solver)
    ms = (perf_counter() - t0) * 1000
    if res.status != "OK" or res.kpis is None:
        return res.status, None, ms
    return res.status, objective.cost(inst, res.kpis, scale or objective.scales(inst)), ms


def references(inst: Instance) -> dict[str, float | str | None]:
    """Costi di EDD, ATC con ogni k e della migliore tra queste regole (``BEST_RULE``)."""
    scale = objective.scales(inst)
    refs: dict[str, float | str | None] = {"EDD": plan_cost(inst, edd, "EDD", scale)[1]}
    for k in ATC_K_VALUES:
        refs[f"ATC_k{k:g}"] = plan_cost(inst, make_atc(k), "ATC", scale)[1]
    ok = [(refs[n], n) for n in RULE_REFS if refs[n] is not None]
    best = min(ok) if ok else (None, None)
    refs["BEST_RULE"], refs["best_rule_name"] = best
    return refs


def evaluate(cases: list[Case], policies: dict[str, Callable[[], Rule]],
             progress: bool = False, portfolio: bool = False) -> list[dict]:
    """Una riga per (istanza, policy). ``policies``: nome -> funzione che crea la ``Rule``.

    La regola si crea una volta per policy e si usa su tutte le istanze, come farebbe il servizio.
    Con ``portfolio`` c'è anche una riga ``PORTFOLIO:<nome>`` per ogni policy che non è una regola,
    con il piano scelto da ``dispatcher.portfolio.choose`` (``source`` dice da dove viene).
    """
    rules = {name: make() for name, make in policies.items()}
    rows = []
    for i, case in enumerate(cases, 1):
        inst = case.instance
        refs = references(inst)
        scale = objective.scales(inst)
        for name, rule in rules.items():
            solver = name if name in ("EDD", "ATC") else "POLICY"   # valori di PlanResult.solver
            status, cost, ms = plan_cost(inst, rule, solver, scale)
            rows.append({"instance": case.key, "profile": case.profile, "split": case.split,
                         "activities": len(inst.activities), "policy": name, "status": status,
                         "source": name, "cost": cost, "ms": round(ms, 2), **refs,
                         "teacher": case.teacher_cost, "replay": case.replay_cost})
            if portfolio and solver == "POLICY":
                t0 = perf_counter()
                choice = choose(inst, policies[name])
                ms = (perf_counter() - t0) * 1000
                rows.append({**rows[-1], "policy": f"PORTFOLIO:{name}",
                             "status": choice.result.status, "source": choice.source,
                             "cost": choice.cost, "ms": round(ms, 2)})
        if progress and (i % 10 == 0 or i == len(cases)):
            print(f"  {i}/{len(cases)} istanze", file=sys.stderr)
    return rows


def _ratio(cost: float | None, ref: float | None) -> float | None:
    """costo / riferimento; None se uno dei due manca o non è positivo."""
    if cost is None or ref is None or cost <= 0 or ref <= 0:
        return None
    return cost / ref


def _geo_gap(ratios: list[float]) -> float | None:
    """Media geometrica dei rapporti, meno 1."""
    if not ratios:
        return None
    return round(math.exp(mean(math.log(r) for r in ratios)) - 1, 6)


def _outcome(cost: float | None, ref: float | None) -> str | None:
    """win / tie / loss della policy contro un riferimento; None se il riferimento manca."""
    if ref is None:
        return None
    if cost is None or cost > ref + TIE:
        return "loss"
    return "win" if cost < ref - TIE else "tie"


def _mean(values: list[float]) -> float | None:
    return round(mean(values), 6) if values else None


def metrics(rows: list[dict]) -> dict:
    """Metriche di un gruppo di righe della stessa policy."""
    ok = [r for r in rows if r["cost"] is not None]
    out: dict = {"instances": len(rows), "infeasible": len(rows) - len(ok),
                 "mean_cost": _mean([r["cost"] for r in ok]),
                 "avg_inference_ms": _mean([r["ms"] for r in rows])}
    for name, col in COMPARISONS.items():
        out[f"mean_cost_{name}"] = _mean([r[col] for r in rows if r[col] is not None])
        ratios = [x for r in rows if (x := _ratio(r["cost"], r[col])) is not None]
        out[f"gap_vs_{name}"] = _geo_gap(ratios)
        out[f"median_gap_vs_{name}"] = round(median(ratios) - 1, 6) if ratios else None
    for name in WIN_RATES:
        res = [o for r in rows if (o := _outcome(r["cost"], r[COMPARISONS[name]])) is not None]
        out[f"win_rate_vs_{name}"] = round(res.count("win") / len(res), 4) if res else None
        out[f"tie_rate_vs_{name}"] = round(res.count("tie") / len(res), 4) if res else None
    return out


def summarize(rows: list[dict]) -> dict[str, dict[str, dict]]:
    """policy -> gruppo (ogni profilo e ``ALL``) -> metriche."""
    by: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["policy"]][r["profile"] or "-"].append(r)
        by[r["policy"]]["ALL"].append(r)
    return {p: {g: metrics(rs) for g, rs in sorted(groups.items(), key=lambda x: x[0] == "ALL")}
            for p, groups in by.items()}


def top1_accuracy(scorer: Scorer, csv_path: Path) -> dict:
    """Quota di passi in cui lo scorer mette in cima il candidato del teacher.

    ``top1_nontrivial`` esclude i passi con un solo candidato, dove non c'è scelta.
    """
    groups = hits = nontrivial = hits_nontrivial = 0
    for _, feats, labels in iter_groups(csv_path):
        hit = labels[argmax(scorer(feats))] == 1
        groups += 1
        hits += hit
        if len(labels) > 1:
            nontrivial += 1
            hits_nontrivial += hit
    return {"groups": groups, "top1": round(hits / groups, 4) if groups else None,
            "nontrivial_groups": nontrivial,
            "top1_nontrivial": round(hits_nontrivial / nontrivial, 4) if nontrivial else None}


# ------------------------------------------------------------- tre varianti

# VARIANT_WEIGHTS (pesi dei tre piani del backend) è in dispatcher.portfolio.


def variant_check(cases: list[Case], make_rule: Callable[[], Rule]) -> dict[str, dict]:
    """La policy reagisce ai pesi? Per ogni istanza costruisce i tre piani di ``VARIANT_WEIGHTS``.

    Per profilo e in totale: quota di istanze con piani non tutti uguali e con tre piani diversi;
    quota di varianti il cui piano è il migliore dei tre secondo i propri pesi (``own_best``);
    costo rispetto alla migliore regola calcolata con gli stessi pesi, per variante.
    """
    rule = make_rule()
    per_case = []
    for case in cases:
        plans, costs_by = {}, {}
        for v, w in VARIANT_WEIGHTS.items():
            inst = case.instance.model_copy(update={"objective_weights": dict(w)})
            res = run(inst, rule, "POLICY")
            if res.status != "OK" or res.kpis is None:
                plans[v] = None
                continue
            sig = tuple(sorted((a.activity_id, a.mode_index, a.start_min) for a in res.assignments))
            plans[v] = (sig, res.kpis)
            costs_by[v] = (inst, references(inst)["BEST_RULE"])
        if any(p is None for p in plans.values()):
            per_case.append({"profile": case.profile, "infeasible": True})
            continue
        own_best, gaps = [], {}
        for v, (inst, best_rule) in costs_by.items():
            scale = objective.scales(inst)
            own = objective.cost(inst, plans[v][1], scale)
            others = [objective.cost(inst, plans[u][1], scale) for u in plans if u != v]
            own_best.append(own <= min(others) + TIE)
            gaps[v] = _ratio(own, best_rule)
        sigs = {p[0] for p in plans.values()}
        per_case.append({"profile": case.profile, "infeasible": False,
                         "not_all_equal": len(sigs) > 1, "all_distinct": len(sigs) == 3,
                         "own_best": own_best, "ratios": gaps})
    out = {}
    for g in sorted({c["profile"] or "-" for c in per_case}) + ["ALL"]:
        cs = [c for c in per_case if g == "ALL" or (c["profile"] or "-") == g]
        ok = [c for c in cs if not c["infeasible"]]
        m = {"instances": len(cs), "infeasible": len(cs) - len(ok)}
        if ok:
            m["not_all_equal"] = round(sum(c["not_all_equal"] for c in ok) / len(ok), 4)
            m["all_distinct"] = round(sum(c["all_distinct"] for c in ok) / len(ok), 4)
            flags = [f for c in ok for f in c["own_best"]]
            m["own_best"] = round(sum(flags) / len(flags), 4)
            for v in VARIANT_WEIGHTS:
                rs = [c["ratios"][v] for c in ok if c["ratios"][v] is not None]
                m[f"gap_vs_best_rule_{v}"] = _geo_gap(rs)
        out[g] = m
    return out


def format_variants(name: str, result: dict[str, dict]) -> list[str]:
    lines = [f"Tre varianti con i pesi del backend: {name}",
             f"{'gruppo':<10}{'istanze':>8}{'non OK':>7}{'piani non uguali':>18}{'tre diversi':>12}"
             f"{'piano migliore per i suoi pesi':>32}" + "".join(f"{'vs migl. ' + v:>20}"
                                                                for v in VARIANT_WEIGHTS)]
    for g, m in result.items():
        if "own_best" not in m:
            lines.append(f"{g:<10}{m['instances']:>8}{m['infeasible']:>7}")
            continue
        lines.append(f"{g:<10}{m['instances']:>8}{m['infeasible']:>7}{_rate(m['not_all_equal']):>18}"
                     f"{_rate(m['all_distinct']):>12}{_rate(m['own_best']):>32}"
                     + "".join(f"{_pct(m['gap_vs_best_rule_' + v]):>20}" for v in VARIANT_WEIGHTS))
    return lines


# ---------------------------------------------------------------------- stampa

def _pct(x: float | None) -> str:
    return "-" if x is None else f"{x:+.1%}"


def _rate(x: float | None) -> str:
    return "-" if x is None else f"{x:.0%}"


def _num(x: float | None, fmt: str = ".3f") -> str:
    return "-" if x is None else format(x, fmt)


def format_summary(summary: dict[str, dict[str, dict]]) -> list[str]:
    lines = []
    w = max([len(p) for p in summary] + [8]) + 2      # larghezza della colonna delle policy
    first = next(iter(summary.values()), {})
    lines.append("Costo medio dei riferimenti")
    lines.append(f"{'gruppo':<10}{'istanze':>8}{'EDD':>8}{'ATC k=2':>9}{'migl. regola':>14}"
                 f"{'teacher':>9}{'rigiocato':>11}")
    for g, m in first.items():
        lines.append(f"{g:<10}{m['instances']:>8}{_num(m['mean_cost_edd']):>8}"
                     f"{_num(m['mean_cost_atc']):>9}{_num(m['mean_cost_best_rule']):>14}"
                     f"{_num(m['mean_cost_cp_sat']):>9}{_num(m['mean_cost_replay']):>11}")
    lines.append("")
    lines.append("Policy: costo rispetto ai riferimenti, media geometrica dei rapporti per istanza "
                 "(negativa = meglio)")
    lines.append(f"{'policy':<{w}}{'gruppo':<10}{'non OK':>7}{'costo':>8}"
                 f"{'vs migl.':>10}{'vs ATC':>9}{'vs EDD':>9}{'vs teach.':>10}{'vs rigioc.':>11}"
                 f"{'vince/pari migl.':>18}{'vince ATC':>10}{'vince EDD':>10}{'ms':>8}")
    for p, groups in summary.items():
        for g, m in groups.items():
            wl = f"{_rate(m['win_rate_vs_best_rule'])}/{_rate(m['tie_rate_vs_best_rule'])}"
            lines.append(f"{p:<{w}}{g:<10}{m['infeasible']:>7}{_num(m['mean_cost']):>8}"
                         f"{_pct(m['gap_vs_best_rule']):>10}{_pct(m['gap_vs_atc']):>9}"
                         f"{_pct(m['gap_vs_edd']):>9}{_pct(m['gap_vs_cp_sat']):>10}"
                         f"{_pct(m['gap_vs_replay']):>11}{wl:>18}"
                         f"{_rate(m['win_rate_vs_atc']):>10}{_rate(m['win_rate_vs_edd']):>10}"
                         f"{_num(m['avg_inference_ms'], '.1f'):>8}")
    return lines


# ------------------------------------------------------------------------- CLI

def make_scorers(names: list[str], models: list[Path], seed: int) -> dict[str, Scorer]:
    """Gli scorer da valutare: RANDOM se richiesto e un ``LGBM:<cartella>`` per ogni modello."""
    scorers: dict[str, Scorer] = {}
    if "RANDOM" in names:
        scorers["RANDOM"] = random_scorer(seed)
    if models:
        from .ranker import load, make_scorer   # importa LightGBM solo se serve
        for model_dir in models:
            booster, _ = load(model_dir)
            scorers[f"LGBM:{model_dir.name}"] = make_scorer(booster)
    return scorers


def make_policies(names: list[str], atc_k: float, seed: int,
                  models: list[Path] | None = None) -> dict[str, Callable[[], Rule]]:
    """Le policy da riga di comando: le regole EDD e ATC, RANDOM e i modelli salvati."""
    rules: dict[str, Callable[[], Rule]] = {"EDD": lambda: edd, "ATC": lambda: make_atc(atc_k)}
    policies = {n: rules[n] for n in names if n in rules}
    for name, scorer in make_scorers(names, models or [], seed).items():
        policies[name] = lambda s=scorer: rule_from_scorer(s)
    return policies


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Valuta policy del Dispatcher su uno split del dataset")
    ap.add_argument("--policy", nargs="*", default=["ATC"], choices=["EDD", "ATC", "RANDOM"],
                    help="regole da valutare (servono anche come controllo del banco)")
    ap.add_argument("--model", type=Path, action="append", default=[],
                    help="cartella di un modello salvato da m2.ranker (ripetibile)")
    ap.add_argument("--manifest", type=Path, default=Path("../../dati/datasets/v1/manifest.json"),
                    help="manifest del dataset: split e costi del teacher")
    ap.add_argument("--no-manifest", action="store_true",
                    help="valuta tutte le istanze di --instances, senza split né teacher")
    ap.add_argument("--instances", type=Path, default=Path("../../dati/generated"))
    ap.add_argument("--split", default="test", choices=["train", "val", "test", "all"])
    ap.add_argument("--limit", type=int, help="solo le prime N istanze (per prove veloci)")
    ap.add_argument("--atc-k", type=float, default=REFERENCE_ATC_K, help="k della policy ATC")
    ap.add_argument("--seed", type=int, default=0, help="seme della policy RANDOM")
    ap.add_argument("--accuracy", action="store_true",
                    help="anche l'accuratezza top-1 degli scorer sul CSV dello split")
    ap.add_argument("--variants", action="store_true",
                    help="anche il controllo delle tre varianti (pesi del backend) per ogni policy")
    ap.add_argument("--portfolio", action="store_true",
                    help="anche il piano del servizio: il più economico tra policy e regole")
    ap.add_argument("--csv", type=Path, help="una riga per istanza e policy")
    ap.add_argument("--json", type=Path, help="riassunto con le metriche")
    args = ap.parse_args(argv)
    if args.atc_k <= 0:
        ap.error("--atc-k deve essere positivo")
    if not args.policy and not args.model:
        ap.error("niente da valutare: indica --policy o --model")
    manifest = None if args.no_manifest else args.manifest
    if manifest is not None and not manifest.exists():
        ap.error(f"{manifest} non esiste (oppure --no-manifest)")
    if args.accuracy and (manifest is None or args.split == "all"):
        ap.error("--accuracy richiede il manifest e uno split train, val o test")

    cases = load_cases(args.instances, manifest, args.split, args.limit)
    if not cases:
        print("Nessuna istanza da valutare", file=sys.stderr)
        return 1
    policies = make_policies(args.policy, args.atc_k, args.seed, args.model)
    print(f"{len(cases)} istanze ({args.split}), policy: {', '.join(policies)}", file=sys.stderr)
    rows = evaluate(cases, policies, progress=True, portfolio=args.portfolio)
    summary = summarize(rows)

    accuracy = {}
    if args.accuracy:
        csv_path = manifest.parent / f"{args.split}.csv"
        # scorer nuovi: RANDOM riparte dal suo seme, come nel rollout
        for name, scorer in make_scorers(args.policy, args.model, args.seed).items():
            accuracy[name] = top1_accuracy(scorer, csv_path)

    print("\n".join(format_summary(summary)))
    variants = {}
    if args.variants:
        for name, make in policies.items():
            variants[name] = variant_check(cases, make)
            print()
            print("\n".join(format_variants(name, variants[name])))
    for name, acc in accuracy.items():
        print(f"\nAccuratezza top-1 di {name} su {csv_path.name}: {acc['top1']:.1%} "
              f"({acc['groups']} passi); senza i passi con un solo candidato: "
              f"{acc['top1_nontrivial']:.1%}")

    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    if args.json:
        report = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "manifest": manifest.as_posix() if manifest else None, "split": args.split,
                  "instances": len(cases), "atc_k_values": ATC_K_VALUES,
                  "policies": summary, "accuracy": accuracy, "variants": variants}
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
