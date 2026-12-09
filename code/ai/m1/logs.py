"""Convertitori dei log di eventi per M1: da CSV e XES a una tabella unica di durate osservate.

Ogni riga è un'**osservazione**: un'attività di un caso, con inizio, fine e durata in minuti.
Le osservazioni sono di due tipi, secondo quello che il log registra:

- ``PROCESSING``: il log ha inizio e fine dell'attività, la durata è il tempo di lavorazione.
  Production Analysis (Levy, 2014) ha inizio e fine di ogni rapporto di lavoro; in BPI Challenge
  2017 le attività ``W_`` hanno ``start``, ``suspend``, ``resume`` e ``complete``, e la durata è
  la somma dei tratti attivi (le sospensioni non contano);
- ``LEAD_TIME``: il log ha solo il completamento dei passi (BPI Challenge 2015, Road Traffic
  Fines), quindi la durata è il tempo di attraversamento dal passo precedente dello stesso caso,
  attesa compresa. È quello che serve a pianificare le pratiche della PA, dove i tempi si
  misurano in giorni.

Le colonne sono le stesse per tutti i log (``COLUMNS``). Le feature sono solo quelle note
*prima* di pianificare, perché M1 lavora prima della policy (contratto B, stadio ``CONTEXT``):
tipo di attività, risorsa, attributi del caso, posizione nel caso, ripetizioni, giorno e ora di
inizio del caso, più la storia recente e il carico all'inizio del caso (``m1.history``).
L'inizio e la fine dell'attività servono solo a calcolare la durata e lo split.

Split (documento "Dataset per M1 e M2"): per caso, mai per evento.

- Production Analysis: primo 70% dei casi in ordine di inizio in training, il resto in validazione;
- BPI 2015: comuni 1–4 in training, comune 5 in validazione (un ente mai visto);
- BPI 2017: casi iniziati nel primo semestre 2016 in training, nel secondo in validazione
  (i casi iniziati nel 2017 sono scartati);
- Road Traffic Fines: test finale, da usare una sola volta.

Infine l'ultimo 15% dei casi di training di ogni famiglia, in ordine di inizio, diventa
``calib``: serve alla calibrazione conformale degli intervalli e non al fit dei modelli.

Uso da riga di comando:
    python -m m1.logs --logs <cartella EventLogs> --out <cartella> [--only FACTORY PA ...]

Risultato in <out>: un ``<FAMIGLIA>.csv.gz`` per famiglia e ``manifest.json``.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator

from m1.history import add_history

PROCESSING = "PROCESSING"
LEAD_TIME = "LEAD_TIME"
CALIB_FRACTION = 0.15


@dataclass
class Observation:
    log: str
    family: str
    kind: str
    case_id: str
    activity: str
    resource: str
    start: datetime
    end: datetime
    duration_min: float
    quantity: float | None = None
    category: str = ""
    variant: str = ""
    position: int = 0
    repeat: int = 0
    case_start: datetime | None = None
    split: str = ""
    # storia e carico al momento dell'inizio del caso (m1.history), calcolati solo dal passato
    hist_act_med: float | None = None
    hist_act_n: int = 0
    hist_res_act_med: float | None = None
    hist_all_med: float | None = None
    open_cases: int = 0
    res_open: int = 0


COLUMNS = [f.name for f in fields(Observation)]


@dataclass(frozen=True)
class LogSpec:
    name: str
    family: str
    path: str
    reader: Callable[[Path, "LogSpec"], list[Observation]]


# --- lettura -------------------------------------------------------------------------------

def _ts(value: str) -> datetime:
    """Timestamp ISO-8601 (anche con ``Z``) con il suo fuso orario; senza fuso è considerato
    UTC. Il fuso resta quello del log, così giorno e ora del caso sono quelli locali."""
    t = datetime.fromisoformat(value.strip().replace(" ", "T", 1))
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)


def _minutes(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 60.0


def _float(value: str | None) -> float | None:
    try:
        x = float(value) if value not in (None, "") else None
    except ValueError:
        return None
    return x if x is not None and math.isfinite(x) else None


def iter_xes(path: Path) -> Iterator[tuple[dict[str, str], list[dict[str, str]]]]:
    """Scorre un file XES (anche ``.gz``) un caso alla volta: (attributi del caso, eventi)."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag.rsplit("}", 1)[-1] != "trace":
                continue
            attrs: dict[str, str] = {}
            events: list[dict[str, str]] = []
            for child in el:
                tag = child.tag.rsplit("}", 1)[-1]
                if tag == "event":
                    events.append({c.get("key"): c.get("value") for c in child})
                elif child.get("key") is not None:
                    attrs[child.get("key")] = child.get("value")
            el.clear()
            yield attrs, events


def read_levy(path: Path, spec: LogSpec) -> list[Observation]:
    """Production Analysis (Levy, 2014): una riga per rapporto di lavoro, con inizio e fine."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        text = io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace")
        rows = list(csv.DictReader(text))
    fmt = "%Y/%m/%d %H:%M:%S.%f"
    out = []
    for r in rows:
        start = datetime.strptime(r["Start Timestamp"], fmt).replace(tzinfo=timezone.utc)
        end = datetime.strptime(r["Complete Timestamp"], fmt).replace(tzinfo=timezone.utc)
        out.append(Observation(
            log=spec.name, family=spec.family, kind=PROCESSING, case_id=r["Case ID"],
            activity=r["Activity"].strip(), resource=r["Resource"].strip(), start=start, end=end,
            duration_min=_minutes(start, end), quantity=_float(r.get("Work Order  Qty")),
            category=r.get("Part Desc.", "").strip(), variant=r.get("Report Type", "").strip()))
    return out


def lead_times(spec: LogSpec, case_id: str, events: list[dict[str, str]], *,
               category: str = "", quantity: float | None = None) -> list[Observation]:
    """Log con soli completamenti: durata di un passo = tempo dal completamento precedente."""
    evs = sorted((_ts(e["time:timestamp"]), i, e) for i, e in enumerate(events)
                 if e.get("time:timestamp") and e.get("lifecycle:transition", "complete") == "complete")
    out = []
    for (t0, _, _), (t1, _, e) in zip(evs, evs[1:]):
        out.append(Observation(
            log=spec.name, family=spec.family, kind=LEAD_TIME, case_id=case_id,
            activity=e.get("concept:name", ""), resource=e.get("org:resource", "") or "",
            start=t0, end=t1, duration_min=_minutes(t0, t1), quantity=quantity, category=category))
    return out


def read_bpic15(path: Path, spec: LogSpec) -> list[Observation]:
    out = []
    for attrs, events in iter_xes(path):
        case = f"{spec.name}:{attrs.get('concept:name', '')}"
        out += lead_times(spec, case, events, category=(attrs.get("parts") or "").split(",")[0].strip())
    return out


def read_road_fines(path: Path, spec: LogSpec) -> list[Observation]:
    out = []
    for attrs, events in iter_xes(path):
        first = events[0] if events else {}
        out += lead_times(spec, attrs.get("concept:name", ""), events,
                          category=first.get("vehicleClass", "") or "",
                          quantity=_float(first.get("amount")))
    return out


def read_bpic17(path: Path, spec: LogSpec) -> list[Observation]:
    """BPI 2017: attività di lavoro ``W_``, durata = somma dei tratti tra start/resume e
    suspend/complete. Gli item interrotti (``ate_abort``, ``withdraw``) sono scartati."""
    out = []
    for attrs, events in iter_xes(path):
        case = attrs.get("concept:name", "")
        evs = sorted((_ts(e["time:timestamp"]), i, e) for i, e in enumerate(events)
                     if e.get("concept:name", "").startswith("W_") and e.get("time:timestamp"))
        state: dict[str, dict] = {}
        for t, _, e in evs:
            name, tr = e["concept:name"], e.get("lifecycle:transition", "")
            s = state.get(name)
            if tr == "start":
                state[name] = {"first": t, "open": t, "active": 0.0,
                               "resource": e.get("org:resource", "") or ""}
            elif s is None:
                continue
            elif tr == "suspend" and s["open"] is not None:
                s["active"] += _minutes(s["open"], t)
                s["open"] = None
            elif tr == "resume" and s["open"] is None:
                s["open"] = t
            elif tr == "complete":
                if s["open"] is not None:
                    s["active"] += _minutes(s["open"], t)
                out.append(Observation(
                    log=spec.name, family=spec.family, kind=PROCESSING, case_id=case,
                    activity=name, resource=s["resource"], start=s["first"], end=t,
                    duration_min=s["active"], quantity=_float(attrs.get("RequestedAmount")),
                    category=attrs.get("LoanGoal", "") or "",
                    variant=attrs.get("ApplicationType", "") or ""))
                del state[name]
            elif tr in ("ate_abort", "withdraw"):
                del state[name]
    return out


LOGS = [
    LogSpec("production_levy2014", "FACTORY",
            "Production_Analysis_Levy2014/data.zip", read_levy),
    *[LogSpec(f"bpic15_{i}", "PA", f"BPIC15_{i}/BPIC15_{i}.xes", read_bpic15) for i in range(1, 6)],
    LogSpec("bpic17", "SERVICES", "BPIC17/BPI Challenge 2017.xes.gz", read_bpic17),
    LogSpec("road_traffic_fines", "PA",
            "Road_Traffic_Fines/Road_Traffic_Fine_Management_Process.xes.gz", read_road_fines),
]


# --- contesto e split ------------------------------------------------------------------------

def add_context(obs: list[Observation]) -> None:
    """Posizione nel caso, ripetizioni della stessa attività e inizio del caso."""
    by_case: dict[tuple[str, str], list[Observation]] = defaultdict(list)
    for o in obs:
        by_case[(o.log, o.case_id)].append(o)
    for items in by_case.values():
        items.sort(key=lambda o: (o.start, o.end))
        case_start = items[0].start
        seen: dict[str, int] = defaultdict(int)
        for pos, o in enumerate(items):
            o.position, o.repeat, o.case_start = pos, seen[o.activity], case_start
            seen[o.activity] += 1


def base_split(o: Observation) -> str:
    """Split del documento "Dataset per M1 e M2" (prima della parte di calibrazione)."""
    if o.log == "road_traffic_fines":
        return "test"
    if o.log.startswith("bpic15_"):
        return "val" if o.log == "bpic15_5" else "train"
    if o.log == "bpic17":
        if o.case_start < datetime(2016, 7, 1, tzinfo=timezone.utc):
            return "train"
        return "val" if o.case_start < datetime(2017, 1, 1, tzinfo=timezone.utc) else ""
    return ""  # Levy: per quantile dei casi, vedi assign_splits


def assign_splits(obs: list[Observation], levy_train: float = 0.7,
                  calib: float = CALIB_FRACTION) -> list[Observation]:
    """Assegna lo split a ogni osservazione e scarta quelle senza split."""
    case_start: dict[tuple[str, str], datetime] = {}
    for o in obs:
        case_start[(o.log, o.case_id)] = o.case_start
    levy_cases = sorted((t, c) for (log, c), t in case_start.items() if log == "production_levy2014")
    n_train = round(levy_train * len(levy_cases))
    levy = {c: ("train" if i < n_train else "val") for i, (_, c) in enumerate(levy_cases)}
    for o in obs:
        o.split = levy[o.case_id] if o.log == "production_levy2014" else base_split(o)
    # ultimi casi di training di ogni famiglia -> calibrazione
    family_of = {o.log: o.family for o in obs}
    train_cases: dict[str, list[tuple[datetime, str, str]]] = defaultdict(list)
    for (log, c), t in case_start.items():
        train_cases[family_of[log]].append((t, log, c))
    calib_cases = set()
    train_keys = {(o.log, o.case_id) for o in obs if o.split == "train"}
    for fam, cases in train_cases.items():
        cases = sorted(x for x in cases if (x[1], x[2]) in train_keys)
        k = round(calib * len(cases))
        calib_cases |= {(log, c) for _, log, c in cases[len(cases) - k:]}
    for o in obs:
        if (o.log, o.case_id) in calib_cases:
            o.split = "calib"
    return [o for o in obs if o.split and o.duration_min >= 0]


# --- scrittura e lettura della tabella -----------------------------------------------------

def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.isoformat(timespec="seconds")
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v)


def write_csv(obs: list[Observation], path: Path) -> None:
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for o in obs:
            d = asdict(o)
            w.writerow([_cell(d[c]) for c in COLUMNS])


def read_csv(path: Path) -> list[dict[str, str]]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def convert(logs_dir: Path, out: Path, only: list[str] | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    families: dict[str, list[Observation]] = defaultdict(list)
    sources = {}
    for spec in LOGS:
        if only and spec.family not in only:
            continue
        path = logs_dir / spec.path
        if not path.exists():
            print(f"manca {path}: saltato", file=sys.stderr)
            continue
        obs = spec.reader(path, spec)
        print(f"{spec.name}: {len(obs)} osservazioni", file=sys.stderr)
        families[spec.family] += obs
        sources[spec.name] = {"file": spec.path, "sha256": _sha256(path), "family": spec.family}
    manifest = {"format": "1.0", "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "sources": sources, "calib_fraction": CALIB_FRACTION, "families": {}}
    for fam, obs in sorted(families.items()):
        add_context(obs)
        add_history(obs)
        obs = assign_splits(obs)
        target = out / f"{fam}.csv.gz"
        write_csv(obs, target)
        counts: dict[str, dict[str, int]] = defaultdict(lambda: {"rows": 0, "cases": 0})
        cases: dict[str, set] = defaultdict(set)
        for o in obs:
            counts[o.split]["rows"] += 1
            cases[o.split].add((o.log, o.case_id))
        for s in counts:
            counts[s]["cases"] = len(cases[s])
        manifest["families"][fam] = {
            "file": target.name, "sha256": _sha256(target),
            "kinds": sorted({o.kind for o in obs}), "splits": dict(sorted(counts.items())),
            "activities": len({o.activity for o in obs}), "resources": len({o.resource for o in obs})}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                       encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Converte i log di eventi nelle osservazioni per M1")
    ap.add_argument("--logs", type=Path, required=True, help="cartella Dataset/EventLogs")
    ap.add_argument("--out", type=Path, required=True, help="cartella di output")
    ap.add_argument("--only", nargs="+", help="solo queste famiglie (FACTORY, PA, SERVICES)")
    args = ap.parse_args(argv)
    manifest = convert(args.logs, args.out, args.only)
    print(json.dumps(manifest["families"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
