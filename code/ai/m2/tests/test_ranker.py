import csv
import json
import random

import numpy as np
import pytest

pytest.importorskip("lightgbm")

from dispatcher.generator import FACTORY, generate_instance  # noqa: E402
from dispatcher.simulator import run  # noqa: E402
from m2.dataset import META_COLUMNS  # noqa: E402
from m2.evaluate import make_policies  # noqa: E402
from m2.features import FEATURE_NAMES  # noqa: E402
from m2.policy import rule_from_scorer  # noqa: E402
from m2.ranker import (fit_and_save, load, load_split, make_scorer, top1,  # noqa: E402
                       train)

END = FEATURE_NAMES.index("end_rel")


def write_split(path, n_groups, seed):
    """Passi sintetici: il candidato del "teacher" è quello con end_rel più bassa."""
    rng = random.Random(seed)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=META_COLUMNS + FEATURE_NAMES)
        w.writeheader()
        for g in range(n_groups):
            feats = [{n: rng.random() for n in FEATURE_NAMES} for _ in range(rng.randint(1, 6))]
            best = min(range(len(feats)), key=lambda i: feats[i]["end_rel"])
            for i, f in enumerate(feats):
                w.writerow({"instance": f"I{g // 20}", "step": g % 20, "activity_id": f"A{i}",
                            "mode_index": 0, "label": int(i == best), "teacher_rank": 0, **f})


@pytest.fixture
def dataset(tmp_path):
    d = tmp_path / "v0"
    d.mkdir()
    write_split(d / "train.csv", 400, 0)
    write_split(d / "val.csv", 100, 1)
    manifest = {"version": "v0", "stats": {s: {"sha256": "x"} for s in ("train", "val")}}
    (d / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return d


def test_load_split_groups(dataset):
    data = load_split(dataset / "val.csv")
    assert data.n_groups == 100 and data.groups.sum() == len(data.y) == data.X.shape[0]
    assert data.X.shape[1] == len(FEATURE_NAMES)
    # una sola etichetta 1 per passo
    start = 0
    for size in data.groups:
        assert data.y[start:start + size].sum() == 1
        start += size


def test_learns_a_simple_rule(dataset):
    tr, va = load_split(dataset / "train.csv"), load_split(dataset / "val.csv")
    booster = train(tr, va, {"min_data_in_leaf": 5, "num_leaves": 7}, rounds=200, patience=30)
    assert top1(booster.predict(va.X), va) > 0.9
    # oracolo: punteggio = -end_rel indovina sempre
    assert top1(-va.X[:, END], va) == 1.0


def test_save_load_and_policy(dataset, tmp_path):
    out = tmp_path / "model"
    meta = fit_and_save(dataset, out, {"min_data_in_leaf": 5, "num_leaves": 7}, 100, 20)
    assert meta["dataset_version"] == "v0" and meta["val"]["top1"] > 0.9
    booster, saved = load(out)
    assert saved["features"] == FEATURE_NAMES and saved["model_sha256"]
    scores = make_scorer(booster)([[0.0] * len(FEATURE_NAMES)] * 3)
    assert len(scores) == 3
    # il modello guida il Dispatcher fino a un piano ammissibile
    res = run(generate_instance(FACTORY, 5), rule_from_scorer(make_scorer(booster)), "POLICY")
    assert res.status == "OK"
    # e il banco lo accetta come policy
    assert list(make_policies([], 2.0, 0, [out])) == ["LGBM:model"]


def test_rejects_model_with_other_features(dataset, tmp_path):
    out = tmp_path / "model"
    fit_and_save(dataset, out, {"min_data_in_leaf": 5}, 20, 5)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    meta["features"] = FEATURE_NAMES[:-1]
    (out / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError):
        load(out)


def test_top1_ties_pick_first():
    from m2.ranker import RankData
    data = RankData(np.zeros((3, 1)), np.array([1, 0, 0]), np.array([2, 1]), ["a", "a"])
    assert top1(np.zeros(3), data) == 0.5


def test_publish_and_serve(dataset, tmp_path):
    """Un modello pubblicato si carica nel servizio attraverso il loader scritto nel meta.json."""
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from dispatcher import service
    from m2.ranker import publish

    model = tmp_path / "pilota"
    fit_and_save(dataset, model, {"min_data_in_leaf": 5, "num_leaves": 7}, 50, 10)
    metrics = {"instances": 2, "gap_vs_best_rule": 0.1, "gap_vs_atc": 0.2, "gap_vs_edd": -0.1,
               "win_rate_vs_atc": 0.5, "win_rate_vs_edd": 0.5, "avg_inference_ms": 3.0}
    evaluation = tmp_path / "eval.json"
    evaluation.write_text(json.dumps({"split": "test", "instances": 2,
                                      "policies": {"LGBM:pilota": {"ALL": metrics}}}),
                          encoding="utf-8")
    # ACTIVE solo se non peggiore di ATC ed EDD (contratto C): qui ATC è migliore
    with pytest.raises(ValueError):
        publish(model, "0.0.1", evaluation, tmp_path / "pub", status="ACTIVE")
    out = publish(model, "0.0.1", evaluation, tmp_path / "pub")
    assert out.name == "m2-lgbm-0.0.1"
    record = json.loads((out / "model_version.json").read_text(encoding="utf-8"))
    assert record["status"] == "CANDIDATE" and record["metrics"]["gap_vs_atc"] == 0.2
    assert "INSERT INTO model_version" in (out / "model_version.sql").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        publish(model, "0.0.1", evaluation, tmp_path / "pub")

    service.set_policy(service.load_policy(out))
    try:
        client = TestClient(service.app)
        assert client.get("/health").json()["models_loaded"] == {"policy": "m2-lgbm-0.0.1"}
        body = generate_instance(FACTORY, 2).model_dump(mode="json", by_alias=True)
        body.pop("source")
        body["horizon"] = {"start": "2026-12-07T08:00:00+01:00", "length_min": 100_000}
        res = client.post("/optimize", json=body).json()
        assert res["status"] == "OK" and res["solver"] in ("POLICY", "ATC", "EDD")
        if res["solver"] == "POLICY":
            assert res["model_versions"] == {"policy": "m2-lgbm-0.0.1"}
    finally:
        service.set_policy(None)
