"""Costo in euro nell'obiettivo (contratto B.1 v1.3, decisione P9): KPI, regola della macchina meno
cara, portafoglio per i piani ECONOMIC ({"cost": 1}) e FAST ({"makespan": 1})."""

from __future__ import annotations

import random

import pytest

from dispatcher import objective
from dispatcher.generator import FACTORY, PA, generate_instance
from dispatcher.plan import Assignment, compute_kpis
from dispatcher.portfolio import VARIANT_WEIGHTS, choose, rule_plans, with_weights
from dispatcher.rules import make_cheapest
from dispatcher.simulator import run
from dispatcher.testing import make


def with_costs(inst, seed=0):
    """Un costo orario diverso per ogni risorsa (le istanze generate non ne hanno)."""
    rng = random.Random(seed)
    return inst.model_copy(update={"resources": [
        r.model_copy(update={"cost_per_hour": float(rng.choice([30, 45, 55, 65, 72, 80, 95]))})
        for r in inst.resources]})


def test_the_cost_kpi_is_the_backend_formula():
    # stesso caso di PlanningContextTest.kpisFollowTheBackendFormula: (120*65 + 180*80) / 60 = 370
    inst = make([{"id": "LASER", "cost_per_hour": 65}, {"id": "CNC1", "cost_per_hour": 80}, "PAINT"],
                ["J"], [("T", "J", [(["LASER"], 120)]), ("F", "J", [(["CNC1"], 180)]),
                        ("V", "J", [(["PAINT"], 60)])])
    asg = [Assignment(activity_id="T", mode_index=0, resource_ids=["LASER"], start_min=0, end_min=120),
           Assignment(activity_id="F", mode_index=0, resource_ids=["CNC1"], start_min=120, end_min=300),
           Assignment(activity_id="V", mode_index=0, resource_ids=["PAINT"], start_min=300, end_min=360)]
    assert compute_kpis(inst, asg, total_setup_min=30).total_cost == 370.0


def test_without_costs_nothing_changes():
    inst = generate_instance(FACTORY, 1)
    assert objective.min_cost(inst) == 0
    assert objective.scales(inst)["cost"] == 1.0
    assert len(rule_plans(inst)) == 5                     # EDD e ATC, senza le regole economiche
    assert run(inst, make_cheapest(), "EDD").kpis.total_cost == 0


@pytest.mark.parametrize("profile", [FACTORY, PA])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_the_cheapest_rule_reaches_the_minimum_cost(profile, seed):
    inst = with_costs(with_weights(generate_instance(profile, seed), {"cost": 1.0}), seed)
    for order in ("EDD", "ATC"):
        res = run(inst, make_cheapest(order), order)
        assert res.status == "OK"
        assert res.kpis.total_cost == pytest.approx(objective.min_cost(inst), abs=0.01)


@pytest.mark.parametrize("profile", [FACTORY, PA])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_economic_is_the_cheapest_and_fast_the_quickest(profile, seed):
    base = with_costs(generate_instance(profile, seed), seed)
    eco = choose(with_weights(base, VARIANT_WEIGHTS["ECONOMIC"]))
    tried = [res for _, res in rule_plans(with_weights(base, VARIANT_WEIGHTS["ECONOMIC"]))
             if res.status == "OK"]
    assert eco.result.kpis.total_cost == pytest.approx(min(r.kpis.total_cost for r in tried), abs=0.01)
    # a parità di costo vince il ritardo pesato più basso
    same = [r for r in tried if abs(r.kpis.total_cost - eco.result.kpis.total_cost) < 0.01]
    assert eco.result.kpis.weighted_tardiness == min(r.kpis.weighted_tardiness for r in same)

    fast = choose(with_weights(base, VARIANT_WEIGHTS["FAST"]))
    tried = [res for _, res in rule_plans(with_weights(base, VARIANT_WEIGHTS["FAST"])) if res.status == "OK"]
    assert fast.result.kpis.makespan_min == min(r.kpis.makespan_min for r in tried)


def test_when_nothing_fits_edd_explains_why_also_for_cost():
    # 2 ore di lavoro in un orizzonte di 1 ora: nessun piano è ammissibile
    inst = make([{"id": "M", "availability": [[0, 60]], "cost_per_hour": 50}], ["J"],
                [("A", "J", [(["M"], 120)])])
    choice = choose(with_weights(inst, {"cost": 1.0}))
    assert choice.result.status == "INFEASIBLE" and choice.source == "EDD"
