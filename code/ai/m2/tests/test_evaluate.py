import csv
import json

import pytest

from dispatcher import objective
from dispatcher.generator import FACTORY, PA, generate_dataset, generate_instance
from dispatcher.rules import make_atc, solve_atc
from dispatcher.simulator import run
from dispatcher.testing import plan_of
from m2.dataset import META_COLUMNS
from m2.evaluate import (ATC_K_VALUES, ATC_REF, RULE_REFS, Case, evaluate, load_cases, main,
                         metrics, references, summarize, top1_accuracy)
from m2.features import FEATURE_NAMES
from m2.policy import argmax, random_scorer, rule_from_scorer


def case(profile, seed):
    inst = generate_instance(profile, seed)
    return Case(f"{profile.code}/seed-{seed}", profile.code, "test", inst)


@pytest.mark.parametrize("profile", [FACTORY, PA])
def test_atc_policy_matches_solve_atc(profile):
    """Il banco valutato con ATC deve ridare esattamente il costo di solve_atc."""
    c = case(profile, 1)
    rows = evaluate([c], {"ATC": lambda: make_atc(2.0)})
    expected = objective.cost(c.instance, solve_atc(c.instance).kpis)
    assert rows[0]["status"] == "OK"
    assert rows[0]["cost"] == expected == rows[0][ATC_REF]
    m = summarize(rows)["ATC"]["ALL"]
    assert m["gap_vs_atc"] == 0 and m["tie_rate_vs_atc"] == 1.0 and m["win_rate_vs_atc"] == 0


def test_best_rule_is_cheapest_rule():
    refs = references(generate_instance(PA, 2))
    assert refs["BEST_RULE"] == min(refs[n] for n in RULE_REFS)
    assert refs[refs["best_rule_name"]] == refs["BEST_RULE"]


def test_same_best_rule_as_service():
    """BEST_RULE è il piano che il servizio restituisce senza policy (portafoglio di sole regole)."""
    from dispatcher.portfolio import choose
    inst = generate_instance(FACTORY, 3)
    served = choose(inst)
    assert served.cost == references(inst)["BEST_RULE"]
    assert objective.cost(inst, served.result.kpis) == references(inst)["BEST_RULE"]


def test_portfolio_rows_are_never_worse_than_the_best_rule():
    cases = [Case(f"F{s}", "FACTORY", "val", generate_instance(FACTORY, s)) for s in (1, 2)]
    worst = {"WORST": lambda: (lambda d, cands: max(cands, key=lambda c: c.end_min))}
    rows = evaluate(cases, worst, portfolio=True)
    assert [r["policy"] for r in rows] == ["WORST", "PORTFOLIO:WORST"] * 2
    for r in rows:
        if r["policy"].startswith("PORTFOLIO"):
            assert r["cost"] <= r["BEST_RULE"] and r["source"]


def test_rule_from_scorer_follows_the_scores():
    inst = generate_instance(FACTORY, 4)
    # punteggi uguali: vince il primo candidato
    first = run(inst, rule_from_scorer(lambda rows: [0.0] * len(rows)), "POLICY")
    assert plan_of(first) == plan_of(run(inst, lambda d, cands: cands[0], "POLICY"))
    # punteggio = -fine relativa: vince il candidato che finisce prima
    col = FEATURE_NAMES.index("end_rel")
    earliest = run(inst, rule_from_scorer(lambda rows: [-r[col] for r in rows]), "POLICY")
    by_end = run(inst, lambda d, cands: min(cands, key=lambda c: c.end_min), "POLICY")
    assert plan_of(earliest) == plan_of(by_end)


def test_rule_from_scorer_rejects_wrong_length():
    inst = generate_instance(PA, 0)
    with pytest.raises(ValueError):
        run(inst, rule_from_scorer(lambda rows: [1.0]), "POLICY")


def test_argmax_first_on_ties():
    assert argmax([1, 3, 3, 2]) == 1


def row(cost, best, **refs):
    base = {"BEST_RULE": best, ATC_REF: best, "EDD": best, "teacher": None, "replay": None}
    return {"cost": cost, "ms": 1.0, **base, **refs}


def test_metrics_wins_ties_losses():
    m = metrics([row(0.9, 1.0), row(1.0, 1.0), row(None, 1.0), row(1.2, 1.0, teacher=1.0)])
    assert m["instances"] == 4 and m["infeasible"] == 1
    assert m["win_rate_vs_best_rule"] == 0.25
    assert m["tie_rate_vs_best_rule"] == 0.25
    assert m["gap_vs_best_rule"] == pytest.approx((0.9 * 1.0 * 1.2) ** (1 / 3) - 1, abs=1e-6)
    assert m["median_gap_vs_best_rule"] == pytest.approx(0.0)
    assert m["gap_vs_cp_sat"] == pytest.approx(0.2)
    assert m["gap_vs_replay"] is None


def test_top1_accuracy(tmp_path):
    path = tmp_path / "test.csv"
    zeros = {n: 0.0 for n in FEATURE_NAMES}

    def line(inst, step, label, duration):
        return {"instance": inst, "step": step, "activity_id": "A", "mode_index": 0,
                "label": label, "teacher_rank": 0, **zeros, "duration": duration}
    rows = [line("x", 0, 0, 1.0), line("x", 0, 1, 2.0),      # preso
            line("x", 1, 1, 1.0),                            # un solo candidato
            line("x", 2, 1, 1.0), line("x", 2, 0, 2.0)]      # sbagliato
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=META_COLUMNS + FEATURE_NAMES)
        w.writeheader()
        w.writerows(rows)
    col = FEATURE_NAMES.index("duration")
    acc = top1_accuracy(lambda feats: [f[col] for f in feats], path)
    assert acc == {"groups": 3, "top1": round(2 / 3, 4), "nontrivial_groups": 2,
                   "top1_nontrivial": 0.5}


def test_cli_on_a_manifest(tmp_path):
    generated = tmp_path / "generated"
    generate_dataset(FACTORY, generated, count=2)
    entries = [{"key": "FACTORY/seed-0", "split": "test", "profile": "FACTORY",
                "teacher_cost": 0.5, "replay_cost": 0.55},
               {"key": "FACTORY/seed-1", "split": "val", "profile": "FACTORY",
                "teacher_cost": 0.6, "replay_cost": 0.6}]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"instances": entries}), encoding="utf-8")

    cases = load_cases(generated, manifest, "test")
    assert [c.key for c in cases] == ["FACTORY/seed-0"] and cases[0].teacher_cost == 0.5
    assert len(load_cases(generated, manifest, "all")) == 2

    out = tmp_path / "summary.json"
    assert main(["--manifest", str(manifest), "--instances", str(generated), "--split", "test",
                 "--policy", "ATC", "RANDOM", "--json", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    atc = report["policies"]["ATC"]["ALL"]
    assert atc["instances"] == 1 and atc["mean_cost_cp_sat"] == 0.5
    assert atc["gap_vs_cp_sat"] == pytest.approx(atc["mean_cost"] / 0.5 - 1, abs=1e-6)
    assert set(report["policies"]) == {"ATC", "RANDOM"}


def test_random_scorer_is_reproducible():
    rows = [[0.0]] * 5
    assert random_scorer(3)(rows) == random_scorer(3)(rows)


def test_variant_check_rule_that_ignores_weights():
    """ATC non guarda i pesi: tre piani uguali, e ognuno è (a pari merito) il migliore per i suoi."""
    from m2.evaluate import VARIANT_WEIGHTS, variant_check
    res = variant_check([case(FACTORY, 6), case(PA, 6)], lambda: make_atc(2.0))
    m = res["ALL"]
    assert m["instances"] == 2 and m["infeasible"] == 0
    assert m["not_all_equal"] == 0 and m["all_distinct"] == 0 and m["own_best"] == 1.0
    assert set(res) == {"FACTORY", "PA", "ALL"}
    # le istanze generate non hanno costi orari: per ECONOMIC ({"cost": 1}) il rapporto non c'è
    assert m["gap_vs_best_rule_ECONOMIC"] is None
    assert all(m[f"gap_vs_best_rule_{v}"] >= 0 for v in ("BALANCED", "FAST"))


def test_variant_weights_match_backend_formula():
    """Stessa formula di PlanAssembler.objectiveWeights (AI_COST_OBJECTIVE=true) con i cursori a 5."""
    from m2.evaluate import VARIANT_WEIGHTS
    r = (2, 5, 5)
    assert list(VARIANT_WEIGHTS["BALANCED"].values()) == [round(x / sum(r) * 1000) / 1000 for x in r]
    assert VARIANT_WEIGHTS["ECONOMIC"] == {"cost": 1.0}
    assert VARIANT_WEIGHTS["FAST"] == {"makespan": 1.0}
