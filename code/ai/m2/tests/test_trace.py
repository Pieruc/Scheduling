"""Tracciamento della policy (m2.trace): stesso piano, con ogni decisione scritta su file."""

import json

from dispatcher.generator import FACTORY, generate_instance
from dispatcher.simulator import run
from m2.features import FEATURE_NAMES
from m2.policy import rule_from_scorer
from m2.trace import Tracer, traced_rule

END = FEATURE_NAMES.index("end_rel")


def scorer(rows):
    return [-r[END] for r in rows]          # preferisce chi finisce prima


def test_the_traced_rule_gives_the_same_plan_and_logs_every_step(tmp_path):
    inst = generate_instance(FACTORY, seed=3)
    plain = run(inst, rule_from_scorer(scorer), "POLICY")
    tracer = Tracer(tmp_path / "m2.jsonl")
    traced = run(inst, traced_rule(scorer, tracer, "m2-test"), "POLICY")

    assert [a.model_dump() for a in traced.assignments] == [a.model_dump() for a in plain.assignments]
    events = [json.loads(line) for line in (tmp_path / "m2.jsonl").read_text().splitlines()]
    assert events[0]["type"] == "run" and events[0]["model"] == "m2-test"
    assert events[0]["features"] == FEATURE_NAMES
    steps = [e for e in events if e["type"] == "step"]
    assert len(steps) == len(inst.activities)              # una decisione per attività
    for s in steps:
        chosen = s["candidates"][s["chosen"]]
        if len(s["candidates"]) > 1:                       # input e output del modello
            assert all(len(c["features"]) == len(FEATURE_NAMES) for c in s["candidates"])
            assert chosen["score"] == max(c["score"] for c in s["candidates"])
        else:                                              # passo obbligato: il modello non è chiamato
            assert chosen["features"] is None and chosen["score"] is None


def test_every_plan_is_a_new_run(tmp_path):
    inst = generate_instance(FACTORY, seed=4)
    tracer = Tracer(tmp_path / "m2.jsonl")
    for _ in range(2):
        run(inst, traced_rule(scorer, tracer, "m2-test"), "POLICY")
    events = [json.loads(line) for line in (tmp_path / "m2.jsonl").read_text().splitlines()]
    assert [e["run"] for e in events if e["type"] == "run"] == [1, 2]


def test_numbering_continues_after_a_restart(tmp_path):
    inst = generate_instance(FACTORY, seed=5)
    path = tmp_path / "m2.jsonl"
    run(inst, traced_rule(scorer, Tracer(path), "m2-test"), "POLICY")
    run(inst, traced_rule(scorer, Tracer(path), "m2-test"), "POLICY")     # nuovo Tracer = servizio riavviato
    events = [json.loads(line) for line in path.read_text().splitlines()]
    assert [e["run"] for e in events if e["type"] == "run"] == [1, 2]
