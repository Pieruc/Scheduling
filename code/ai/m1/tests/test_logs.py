import gzip
from datetime import datetime, timezone
from pathlib import Path

import pytest

from m1.logs import (LEAD_TIME, PROCESSING, LogSpec, Observation, add_context, assign_splits,
                     read_bpic17, read_csv, read_road_fines, write_csv)

XES = """<?xml version="1.0" encoding="UTF-8" ?>
<log xmlns="http://www.xes-standard.org/">
{traces}
</log>"""


def trace(case: str, events: list[tuple[str, str, str]], attrs: str = "") -> str:
    evs = "".join(
        f'<event><string key="concept:name" value="{n}"/>'
        f'<string key="lifecycle:transition" value="{tr}"/>'
        f'<string key="org:resource" value="U1"/>'
        f'<date key="time:timestamp" value="{t}"/></event>' for n, tr, t in events)
    return f'<trace><string key="concept:name" value="{case}"/>{attrs}{evs}</trace>'


def write_xes(path: Path, traces: list[str]) -> Path:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(XES.format(traces="\n".join(traces)))
    return path


def test_bpic17_sums_active_time_and_skips_aborted(tmp_path):
    t = trace("A1", [
        ("W_Validate", "schedule", "2016-01-04T08:00:00Z"),
        ("W_Validate", "start", "2016-01-04T09:00:00Z"),
        ("W_Validate", "suspend", "2016-01-04T09:10:00Z"),
        ("W_Validate", "resume", "2016-01-05T09:00:00Z"),
        ("W_Validate", "complete", "2016-01-05T09:05:00Z"),
        ("W_Call", "start", "2016-01-05T10:00:00Z"),
        ("W_Call", "ate_abort", "2016-01-05T10:30:00Z"),
        ("A_Create", "complete", "2016-01-04T07:00:00Z"),
    ], attrs='<string key="LoanGoal" value="Car"/><float key="RequestedAmount" value="5000"/>')
    path = write_xes(tmp_path / "l.xes.gz", [t])
    obs = read_bpic17(path, LogSpec("bpic17", "SERVICES", "", read_bpic17))
    assert len(obs) == 1
    o = obs[0]
    assert (o.kind, o.activity, o.category, o.quantity) == (PROCESSING, "W_Validate", "Car", 5000)
    assert o.duration_min == pytest.approx(15.0)  # 10 + 5 minuti, la sospensione non conta


def test_lead_times_from_completions(tmp_path):
    t = trace("F1", [
        ("Create Fine", "complete", "2006-07-24T00:00:00+02:00"),
        ("Send Fine", "complete", "2006-07-26T00:00:00+02:00"),
        ("Payment", "complete", "2006-07-26T00:00:00+02:00"),
    ])
    path = write_xes(tmp_path / "r.xes.gz", [t])
    obs = read_road_fines(path, LogSpec("road_traffic_fines", "PA", "", read_road_fines))
    assert [(o.kind, o.activity, o.duration_min) for o in obs] == [
        (LEAD_TIME, "Send Fine", 2 * 24 * 60), (LEAD_TIME, "Payment", 0)]
    assert obs[0].start.utcoffset().total_seconds() == 7200  # fuso del log conservato


def _obs(log, case, day, activity="A", family="PA"):
    t = datetime(2016, 1, day, 9, tzinfo=timezone.utc)
    return Observation(log=log, family=family, kind=LEAD_TIME, case_id=case, activity=activity,
                       resource="R", start=t, end=t, duration_min=1.0)


def test_context_and_splits():
    obs = [_obs("bpic15_1", f"c{i}", 1 + i) for i in range(20)]
    obs += [_obs("bpic15_1", "c0", 1, "B"), _obs("bpic15_1", "c0", 2, "A")]
    obs += [_obs("bpic15_5", "v1", 3), _obs("road_traffic_fines", "t1", 3)]
    add_context(obs)
    c0 = sorted((o for o in obs if o.case_id == "c0"), key=lambda o: o.position)
    assert [(o.activity, o.repeat) for o in c0] == [("A", 0), ("B", 0), ("A", 1)]
    out = assign_splits(obs)
    split = {(o.log, o.case_id): o.split for o in out}
    assert split[("bpic15_5", "v1")] == "val"
    assert split[("road_traffic_fines", "t1")] == "test"
    calib = sorted(c for (log, c), s in split.items() if s == "calib")
    assert calib == ["c17", "c18", "c19"]  # ultimo 15% dei 20 casi di training, per inizio


def test_csv_roundtrip(tmp_path):
    obs = [_obs("bpic15_1", "c1", 1)]
    add_context(obs)
    obs[0].split = "train"
    write_csv(obs, tmp_path / "x.csv.gz")
    rows = read_csv(tmp_path / "x.csv.gz")
    assert rows[0]["case_start"] == "2016-01-01T09:00:00+00:00"
    assert rows[0]["duration_min"] == "1" and rows[0]["split"] == "train"


def _timed(case, activity, start_h, end_h, resource="R", log="bpic17"):
    base = datetime(2016, 1, 1, tzinfo=timezone.utc).timestamp()
    s = datetime.fromtimestamp(base + start_h * 3600, tz=timezone.utc)
    e = datetime.fromtimestamp(base + end_h * 3600, tz=timezone.utc)
    return Observation(log=log, family="SERVICES", kind=PROCESSING, case_id=case,
                       activity=activity, resource=resource, start=s, end=e,
                       duration_min=(end_h - start_h) * 60)


def test_history_uses_only_finished_past():
    from math import log1p

    from m1.history import add_history

    obs = [
        _timed("c1", "A", 0, 1),            # 60 min, finisce alle 1
        _timed("c2", "A", 2, 5),            # 180 min, finisce alle 5
        _timed("c3", "A", 3, 4),            # inizia alle 3: vede solo c1
        _timed("c3", "B", 4, 6),
        _timed("c4", "A", 10, 11, log="other"),  # altro log: non conta
    ]
    add_context(obs)
    add_history(obs)
    c3 = [o for o in obs if o.case_id == "c3"]
    for o in c3:
        assert o.hist_act_med == (pytest.approx(log1p(60)) if o.activity == "A" else None)
        assert o.hist_all_med == pytest.approx(log1p(60))
        assert o.open_cases == 1  # c2 è aperto alle 3
        assert o.res_open == 1    # c2 occupa la risorsa R alle 3
    assert obs[0].hist_act_n == 0 and obs[0].hist_all_med is None
    assert obs[4].hist_act_n == 0  # il primo del suo log non vede gli altri log
