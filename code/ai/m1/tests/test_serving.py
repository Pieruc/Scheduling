"""M1 nel servizio del contratto B: righe di feature, pubblicazione, stime in /optimize."""

from __future__ import annotations

import copy

import pytest

pytest.importorskip("lightgbm")
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from dispatcher import service  # noqa: E402
from dispatcher.checker import check_plan  # noqa: E402
from dispatcher.plan import Assignment  # noqa: E402
from dispatcher.service import ProblemSpec, app, to_instance  # noqa: E402
from m1.serving import feature_rows, load_context, publish  # noqa: E402
from m1.tests.test_train import synthetic  # noqa: E402
from m1.train import train  # noqa: E402

client = TestClient(app)

SPEC = {
    "spec_version": "1.0",
    "domain_profile": "FACTORY",
    "horizon": {"start": "2016-01-04T08:00:00+00:00", "length_min": 10_000},
    "objective_weights": {"makespan": 0.5, "weighted_tardiness": 0.5, "setup": 0.0},
    "resources": [{"id": "R0"}, {"id": "R1"}, {"id": "R2"}],
    "jobs": [{"id": "J1", "release_min": 60, "due_min": 2000}],
    "activities": [
        # in ordine diverso da quello delle precedenze, per controllare la posizione
        {"id": "W", "job_id": "J1", "features": {"activity_type": "weld", "batch_size": 10},
         "modes": [{"resource_ids": ["R1"], "duration_min": None},
                   {"resource_ids": ["R2"], "duration_min": None}]},
        {"id": "C", "job_id": "J1", "features": {"activity_type": "cut", "quantity": 10,
                                                  "material": "STEEL"},
         "modes": [{"resource_ids": ["R0"], "duration_min": 40}]},
        {"id": "P", "job_id": "J1", "features": {"activity_type": "paint", "quantity": 10},
         "modes": [{"resource_ids": ["R2"], "duration_min": None}]},
    ],
    "precedences": [{"from": "C", "to": "W"}, {"from": "W", "to": "P"}],
}


def spec(**changes):
    body = copy.deepcopy(SPEC)
    body.update(changes)
    return body


def test_feature_rows_follow_the_process_order():
    rows = feature_rows(ProblemSpec.model_validate(spec()))
    got = {(aid, idx): r for aid, idx, r in rows}
    assert set(got) == {("W", 0), ("W", 1), ("P", 0)}   # solo i modi senza durata
    assert got[("W", 0)]["position"] == 1 and got[("P", 0)]["position"] == 2
    assert got[("W", 0)]["resource"] == "R1" and got[("W", 1)]["resource"] == "R2"
    assert got[("W", 0)]["quantity"] == 10                  # da batch_size
    assert got[("W", 0)]["case_start"] == "2016-01-04T09:00:00+00:00"  # orizzonte + rilascio


@pytest.fixture(scope="module")
def published(tmp_path_factory):
    root = tmp_path_factory.mktemp("m1")
    model, _ = train(synthetic(300), alpha=0.2, family="FACTORY", version="t")
    model.save(root / "models" / "FACTORY" / "t")
    meta = publish(root / "models", "t", root / "pub", "m1-context-test")
    assert meta["families"] == ["FACTORY"]
    return root / "pub"


@pytest.fixture
def with_context(published):
    service.set_context(load_context(published))
    yield
    service.set_context(None)


def test_optimize_uses_m1_for_missing_durations(with_context):
    body = client.post("/optimize", json=spec()).json()
    assert body["model_versions"]["context"] == "m1-context-test"
    assert "context" in body["timing_ms"]
    adj = {(a["activity_id"], a["mode_index"]): a for a in body["context_adjustments"]}
    assert set(adj) == {("W", 0), ("W", 1), ("P", 0)}
    for a in adj.values():
        assert a["source"] == "M1_ESTIMATE"
        assert a["low"] <= a["value"] <= a["high"] and a["uncertainty"] >= 0
    # nei dati sintetici weld dura in media 120 * (1 + 10/10) = 240 minuti, paint 120
    assert 150 < adj[("W", 0)]["value"] < 330 and adj[("P", 0)]["value"] < adj[("W", 0)]["value"]
    inst, _ = to_instance(ProblemSpec.model_validate(spec()),
                          service._context.estimate(ProblemSpec.model_validate(spec())))
    assert check_plan(inst, [Assignment(**a) for a in body["assignments"]]) == []
    assert client.get("/health").json()["models_loaded"] == {"context": "m1-context-test"}


def test_profile_without_model_falls_back_to_defaults(with_context):
    body = client.post("/optimize", json=spec(domain_profile="PA")).json()
    assert {a["source"] for a in body["context_adjustments"]} == {"DEFAULT_ESTIMATE"}
    assert "context" not in body["model_versions"]
    assert any("non ha un modello per il profilo PA" in w for w in body["warnings"])


def test_broken_m1_never_stops_planning():
    class Broken:
        version = "m1-broken"

        def estimate(self, spec):
            raise RuntimeError("modello rotto")

    service.set_context(Broken())
    try:
        res = client.post("/optimize", json=spec())
    finally:
        service.set_context(None)
    assert res.status_code == 200
    body = res.json()
    assert {a["source"] for a in body["context_adjustments"]} == {"DEFAULT_ESTIMATE"}
    assert any("M1 in errore" in w for w in body["warnings"])


def test_load_context_needs_a_loader(tmp_path):
    (tmp_path / "meta.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        service.load_context(tmp_path)
