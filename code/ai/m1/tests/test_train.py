import random

import numpy as np
import pytest

pytest.importorskip("lightgbm")

from m1.model import ContextModel, conformal_margin  # noqa: E402
from m1.train import train  # noqa: E402

MEAN = {"cut": 30.0, "weld": 120.0, "paint": 60.0}


def synthetic(n_cases: int, seed: int = 0) -> list[dict[str, str]]:
    """Durate lognormali che dipendono da attività e quantità."""
    rng = random.Random(seed)
    rows = []
    for c in range(n_cases):
        split = "train" if c < 0.6 * n_cases else "calib" if c < 0.8 * n_cases else "val"
        qty = rng.choice([1, 5, 10])
        for pos, act in enumerate(MEAN):
            d = MEAN[act] * (1 + qty / 10) * float(np.exp(rng.gauss(0, 0.3)))
            rows.append({"activity": act, "resource": f"R{pos}", "category": "", "variant": "",
                         "quantity": str(qty), "position": str(pos), "repeat": "0",
                         "case_start": "2016-01-04T09:00:00+00:00", "duration_min": f"{d:.2f}",
                         "split": split, "kind": "PROCESSING"})
    return rows


def test_conformal_margin_reaches_coverage():
    rng = np.random.default_rng(0)
    y = rng.normal(size=2000)
    m = conformal_margin(np.full(2000, -0.5), np.full(2000, 0.5), y, alpha=0.2)
    assert np.mean((y >= -0.5 - m) & (y <= 0.5 + m)) >= 0.8
    assert m > 0  # [-0.5, 0.5] copre solo il 38% di una normale: va allargato


def test_train_beats_global_baseline_and_is_calibrated(tmp_path):
    model, report = train(synthetic(600), alpha=0.2, family="TEST", version="t")
    val = report["val"]
    assert val["M1"]["mae"] < val["baseline_global"]["mae"]
    assert val["M1"]["mae"] <= val["baseline_activity"]["mae"]  # la quantità aiuta
    assert 0.72 <= val["M1"]["coverage"] <= 0.9

    model.save(tmp_path / "m")
    loaded = ContextModel.load(tmp_path / "m")
    item = {"activity": "weld", "resource": "R1", "quantity": 10, "position": 1, "repeat": 0,
            "case_start": "2016-01-04T09:00:00+00:00"}
    a, b = model.estimate([item])[0], loaded.estimate([item])[0]
    assert a == b
    assert a.low <= a.value <= a.high
    assert 150 < a.value < 330  # vera mediana: 120 * 2 = 240


def test_unknown_categories_do_not_break_estimates():
    model, _ = train(synthetic(200), alpha=0.2)
    est = model.estimate([{"activity": "never-seen", "resource": "", "quantity": None}])[0]
    assert est.low <= est.value <= est.high and est.value > 0


def test_recalibrate_and_rolling_margins_follow_a_shift():
    from m1.train import rolling_margins

    model, _ = train(synthetic(300), alpha=0.2)
    shifted = synthetic(300, seed=1)
    for i, r in enumerate(shifted):  # durate 2,5 volte più lunghe: il processo è cambiato
        r["duration_min"] = str(float(r["duration_min"]) * 2.5)
        r["case_start"] = f"2016-02-{1 + i % 28:02d}T09:00:00+00:00"
        r["end"] = f"2016-02-{1 + i % 28:02d}T10:00:00+00:00"
    old = model.margin
    assert model.recalibrate(shifted) > old
    model.margin = old
    m = rolling_margins(model, [], shifted, alpha=0.2, min_n=20)
    late = [i for i, r in enumerate(shifted) if r["case_start"] >= "2016-02-15"]
    assert np.all(m[late] > old)  # dopo due settimane il margine si è adattato
