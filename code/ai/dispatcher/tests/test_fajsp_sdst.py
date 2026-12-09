import os
from pathlib import Path

import pytest

from dispatcher.converters.fajsp import FajspFormatError, parse_fajsp
from dispatcher.converters.fajsp import convert_file as convert_fajsp
from dispatcher.converters.fjsp_sdst import SdstFormatError, parse_fjs_sdst
from dispatcher.converters.fjsp_sdst import convert_file as convert_sdst
from dispatcher.rules import solve_edd
from dispatcher.validation import validate_instance

# 2 job, 2 macchine. J1: O1 su M1(25) o M2(37); O2 su M1(32) o M2(24). J2: O1 su M1(45).
# Poi una matrice 3x3 di setup per macchina (operazioni J1-O1, J1-O2, J2-O1).
SDST = """2 2 2
2 2 1 25 2 37 2 1 32 2 24
1 1 1 45

9 3 4
5 9 6
7 8 9
9 1 0
2 9 0
0 0 9
"""


def test_sdst_setups_only_between_eligible_distinct_activities():
    inst = parse_fjs_sdst(SDST, dataset="test", instance="mini")
    got = {(s.resource_id, s.from_activity, s.to_activity): s.duration_min
           for s in inst.setup_times}
    assert got == {
        ("M1", "J1-O1", "J1-O2"): 3, ("M1", "J1-O1", "J2-O1"): 4,
        ("M1", "J1-O2", "J1-O1"): 5, ("M1", "J1-O2", "J2-O1"): 6,
        ("M1", "J2-O1", "J1-O1"): 7, ("M1", "J2-O1", "J1-O2"): 8,
        # M2: J2-O1 non può andarci, i setup verso e da J2-O1 non servono
        ("M2", "J1-O1", "J1-O2"): 1, ("M2", "J1-O2", "J1-O1"): 2,
    }
    assert validate_instance(inst) == []


@pytest.mark.parametrize("text", [
    SDST.rsplit("\n", 2)[0],                       # manca l'ultima riga di setup
    SDST.replace("9 1 0", "9 1"),                  # riga corta
    SDST.replace("9 1 0", "9 -1 0"),               # setup negativo
])
def test_sdst_malformed(text):
    with pytest.raises(SdstFormatError):
        parse_fjs_sdst(text, dataset="test", instance="bad")


# 5 operazioni, 3 precedenze, 2 macchine: 0 -> 2, 1 -> 2 (assemblaggio), 2 -> 3; 4 da sola.
FAJSP = """5 3 2
0 2
1 2
2 3
1 0 10
2 0 5 1 7
1 1 8
1 0 4
1 1 6
"""


def test_fajsp_jobs_are_connected_components():
    inst = parse_fajsp(FAJSP, dataset="test", instance="mini")
    assert [r.id for r in inst.resources] == ["M1", "M2"]
    assert [j.id for j in inst.jobs] == ["J1", "J2"]
    assert [(a.id, a.job_id) for a in inst.activities] == [
        ("J1-O1", "J1"), ("J1-O2", "J1"), ("J1-O3", "J1"), ("J1-O4", "J1"), ("J2-O5", "J2")]
    assert [(p.from_, p.to) for p in inst.precedences] == [
        ("J1-O1", "J1-O3"), ("J1-O2", "J1-O3"), ("J1-O3", "J1-O4")]
    assert [(m.resource_ids, m.duration_min) for m in inst.activities[1].modes] == [
        (["M1"], 5), (["M2"], 7)]
    assert validate_instance(inst) == []
    plan = solve_edd(inst)
    start = {a.activity_id: a.start_min for a in plan.assignments}
    end = {a.activity_id: a.end_min for a in plan.assignments}
    assert start["J1-O3"] >= max(end["J1-O1"], end["J1-O2"])  # l'assemblaggio aspetta tutti


@pytest.mark.parametrize("text", [
    "5 3 2\n0 2\n1 2\n1 0 10\n",                   # mancano righe
    FAJSP.replace("1 1 8", "1 2 8"),               # macchina fuori intervallo
    FAJSP.replace("2 3", "2 9"),                   # precedenza verso un'operazione inesistente
    FAJSP.replace("2 0 5 1 7", "2 0 5"),           # coppie mancanti
])
def test_fajsp_malformed(text):
    with pytest.raises(FajspFormatError):
        parse_fajsp(text, dataset="test", instance="bad")


def _data_dir() -> Path:
    default = Path(__file__).resolve().parents[5] / "Dataset" / \
        "Job_Shop_Scheduling_Benchmark_Environments_and_Instances" / "data"
    return Path(os.environ.get("P06_TUE_DATA_DIR", default))


@pytest.mark.parametrize("sub,convert,count", [
    ("fjsp_sdst/fattahi", convert_sdst, 20),
    ("fajsp/yfjs", convert_fajsp, 20),
    ("fajsp/dafjs", convert_fajsp, 30),
])
def test_all_benchmark_files_convert(sub, convert, count):
    root = _data_dir() / sub
    if not root.is_dir():
        pytest.skip(f"dataset non presente in {root}")
    files = sorted(p for p in root.iterdir() if p.is_file())
    assert len(files) == count
    for path in files:
        inst = convert(path, dataset=sub.split("/")[-1])
        assert validate_instance(inst) == [], path
        if convert is convert_sdst:
            assert inst.setup_times, path
