"""Portafoglio: il piano più economico tra policy e regole (decisione P5)."""

from __future__ import annotations

from time import perf_counter

import pytest

from dispatcher import objective
from dispatcher.generator import FACTORY, PA, generate_instance
from dispatcher.portfolio import ATC_K_VALUES, VARIANT_WEIGHTS, choose, rule_plans, with_weights
from dispatcher.rules import edd
from dispatcher.testing import plan_of

RULES = ["EDD"] + [f"ATC k={k:g}" for k in ATC_K_VALUES]


def latest_end(dispatcher, cands):
    """Una "policy" pessima: sceglie il candidato che finisce più tardi."""
    return max(cands, key=lambda c: (c.end_min, c.start_min))


def broken(dispatcher, cands):
    raise RuntimeError("modello rotto")


@pytest.mark.parametrize("profile,seed", [(FACTORY, 1), (PA, 2), (FACTORY, 7)])
def test_never_worse_than_the_best_rule(profile, seed):
    inst = generate_instance(profile, seed)
    choice = choose(inst, lambda: latest_end)
    scale = objective.scales(inst)
    rule_costs = [objective.cost(inst, r.kpis, scale) for _, r in rule_plans(inst)]
    assert choice.cost == min(c for c in choice.costs.values() if c is not None)
    assert choice.cost <= min(rule_costs)
    assert objective.cost(inst, choice.result.kpis, scale) == pytest.approx(choice.cost)


def test_without_policy_it_is_the_best_rule():
    inst = generate_instance(FACTORY, 3)
    choice = choose(inst)
    assert set(choice.costs) == set(RULES) and not choice.from_policy
    assert choice.source in RULES and choice.result.solver in ("EDD", "ATC")


def test_on_a_tie_the_policy_wins():
    # la "policy" è EDD: stesso piano e stesso costo della regola EDD, quindi vince la policy
    inst = generate_instance(PA, 4)
    choice = choose(inst, lambda: edd)
    assert choice.costs["POLICY"] == choice.costs["EDD"]
    assert choice.source != "EDD"          # a parità la policy viene prima della regola
    if choice.source == "POLICY":
        assert plan_of(choice.result) == plan_of(rule_plans(inst)[0][1])


def test_variant_weights_are_tried_when_they_differ():
    inst = with_weights(generate_instance(FACTORY, 5), VARIANT_WEIGHTS["BALANCED"])
    choice = choose(inst, lambda: edd)
    policies = [n for n in choice.costs if n.startswith("POLICY")]
    # i pesi della richiesta sono quelli di BALANCED: si provano tutti gli altri di POLICY_WEIGHTS
    assert policies == ["POLICY", "POLICY@ECONOMIC_V1", "POLICY@FAST_V1", "POLICY@FAST", "POLICY@ECONOMIC"]


def test_a_broken_policy_is_reported_and_the_rules_answer():
    inst = generate_instance(FACTORY, 6)
    choice = choose(inst, lambda: broken)
    assert choice.policy_error and "modello rotto" in choice.policy_error
    assert not choice.from_policy and choice.source in RULES


def test_past_the_deadline_only_the_request_weights_are_tried():
    inst = generate_instance(FACTORY, 8)
    choice = choose(inst, lambda: latest_end, deadline=perf_counter() - 1)
    assert [n for n in choice.costs if n.startswith("POLICY")] == ["POLICY"]
    assert choice.policy_ms > 0
