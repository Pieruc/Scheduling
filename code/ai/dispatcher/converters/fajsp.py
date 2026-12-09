"""Convertitore del flexible job shop con vincoli di assemblaggio (YFJS, DAFJS).

Le precedenze non sono catene ma un grafo: più componenti confluiscono in un assemblaggio.

Formato (repository TU/e, ``data/fajsp``):
    riga 1:           <n_operazioni> <n_precedenze> <n_macchine>
    righe precedenza: <a> <b>: l'operazione a deve finire prima che inizi b (da 0)
    righe operazione: una per operazione, nell'ordine: <k> seguito da k coppie
                      <macchina (da 0)> <durata>

Job: ogni componente connessa del grafo delle precedenze è un prodotto, cioè un job
(``J1``, ``J2``, ... nell'ordine della prima operazione). Le attività si chiamano
``J<job>-O<numero dell'operazione nel file, da 1>``, così restano riconducibili al file.
Le precedenze restano quelle del file, anche quando un'attività ha più predecessori.

Uso da riga di comando:
    python -m dispatcher.converters.fajsp <file o cartella> <cartella di output>
"""

from __future__ import annotations

from pathlib import Path

from ..schema import Activity, Instance, Job, Mode, Precedence, Resource, Source
from ._common import FormatError, int_rows, machine_ids, run_cli


class FajspFormatError(FormatError):
    pass


def _components(n: int, edges: list[tuple[int, int]]) -> list[int]:
    """Componente connessa (ignorando il verso) di ogni operazione, numerate da 0 in ordine
    di prima operazione."""
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    label: dict[int, int] = {}
    out = []
    for i in range(n):
        out.append(label.setdefault(find(i), len(label)))
    return out


def parse_fajsp(text: str, *, dataset: str, instance: str,
                license: str | None = None) -> Instance:
    try:
        rows = int_rows(text)
    except FormatError as exc:
        raise FajspFormatError(str(exc)) from None
    if not rows or len(rows[0]) < 3:
        raise FajspFormatError("intestazione mancante")
    n_ops, n_prec, n_machines = rows[0][:3]
    prec_rows = rows[1:1 + n_prec]
    op_rows = rows[1 + n_prec:]
    if len(prec_rows) != n_prec or any(len(r) != 2 for r in prec_rows):
        raise FajspFormatError(f"attese {n_prec} precedenze di due valori")
    if len(op_rows) != n_ops:
        raise FajspFormatError(f"attese {n_ops} operazioni, trovate {len(op_rows)}")
    edges = []
    for a, b in prec_rows:
        if not (0 <= a < n_ops and 0 <= b < n_ops) or a == b:
            raise FajspFormatError(f"precedenza {a} -> {b} non valida")
        edges.append((a, b))

    mids = machine_ids(n_machines)
    comp = _components(n_ops, edges)
    width = len(str(n_ops))
    ids = [f"J{comp[i] + 1}-O{i + 1:0{width}d}" for i in range(n_ops)]
    activities = []
    for i, tokens in enumerate(op_rows):
        k = tokens[0]
        pairs = tokens[1:]
        if k < 1 or len(pairs) != 2 * k:
            raise FajspFormatError(f"operazione {i}: attese {k} coppie macchina-durata")
        modes = []
        for machine, duration in zip(pairs[0::2], pairs[1::2]):
            if not 0 <= machine < n_machines:
                raise FajspFormatError(f"operazione {i}: macchina {machine} fuori intervallo")
            if duration < 0:
                raise FajspFormatError(f"operazione {i}: durata negativa")
            modes.append(Mode(resource_ids=[mids[machine]], duration_min=duration))
        activities.append(Activity(id=ids[i], job_id=f"J{comp[i] + 1}", modes=modes))

    return Instance(
        source=Source(dataset=dataset, instance=instance, license=license),
        domain_profile="FACTORY",
        resources=[Resource(id=m) for m in mids],
        jobs=[Job(id=f"J{c + 1}") for c in range(max(comp) + 1)] if n_ops else [],
        activities=activities,
        precedences=[Precedence(from_=ids[a], to=ids[b]) for a, b in edges],
    )


def convert_file(path: Path, *, dataset: str, license: str | None = None) -> Instance:
    return parse_fajsp(path.read_text(encoding="utf-8"), dataset=dataset,
                       instance=path.stem, license=license)


def main(argv: list[str] | None = None) -> int:
    return run_cli(parse_fajsp, "Converte istanze FJSP con assemblaggio (YFJS, DAFJS)", argv)


if __name__ == "__main__":
    raise SystemExit(main())
