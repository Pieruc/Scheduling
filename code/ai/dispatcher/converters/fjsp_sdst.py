"""Convertitore del flexible job shop con setup dipendenti dalla sequenza (Fattahi SDST).

Il formato è quello ``.fjs`` (vedi ``fjsp.py``) seguito da una matrice di setup per macchina:

    riga 1:      <n_job> <n_macchine> <massimo operazioni per job>
    righe job:   come in ``.fjs``
    righe setup: per ogni macchina m (nell'ordine) e ogni operazione i (nell'ordine globale
                 dei job), una riga di N interi: il setup su m tra la fine di i e l'inizio
                 della j-esima operazione (N = numero totale di operazioni)

Semantica, come nel repository TU/e (``scheduling_environment/machine.py``): il setup si
applica tra due operazioni consecutive sulla stessa macchina, non prima della prima. La
diagonale (i seguito da i) non ha senso e viene ignorata. Si scrivono solo i setup maggiori di
zero tra operazioni che possono entrambe andare su quella macchina: le altre coppie non
possono mai essere consecutive lì. Il Dispatcher e il teacher usano la stessa semantica.

Uso da riga di comando:
    python -m dispatcher.converters.fjsp_sdst <file o cartella> <cartella di output>
"""

from __future__ import annotations

from pathlib import Path

from ..schema import Instance, SetupTime
from ._common import FormatError, int_rows, run_cli
from .fjsp import FjsFormatError, parse_fjs


class SdstFormatError(FormatError):
    pass


def parse_fjs_sdst(text: str, *, dataset: str, instance: str,
                   license: str | None = None) -> Instance:
    try:
        inst = parse_fjs(text, dataset=dataset, instance=instance, license=license)
        rows = int_rows(text)
    except (FjsFormatError, FormatError) as exc:
        raise SdstFormatError(str(exc)) from None
    n_jobs, n_machines = rows[0][0], rows[0][1]
    setup_rows = rows[1 + n_jobs:]
    acts = inst.activities
    n = len(acts)
    if len(setup_rows) != n_machines * n:
        raise SdstFormatError(f"attese {n_machines * n} righe di setup "
                              f"({n_machines} macchine x {n} operazioni), trovate {len(setup_rows)}")
    eligible = [{rid for mode in a.modes for rid in mode.resource_ids} for a in acts]
    setups: list[SetupTime] = []
    for m, res in enumerate(inst.resources):
        for i in range(n):
            row = setup_rows[m * n + i]
            if len(row) != n:
                raise SdstFormatError(f"{res.id}, operazione {i + 1}: attesi {n} valori, "
                                      f"trovati {len(row)}")
            if res.id not in eligible[i]:
                continue
            for j, value in enumerate(row):
                if value < 0:
                    raise SdstFormatError(f"{res.id}: setup negativo")
                if i != j and value > 0 and res.id in eligible[j]:
                    setups.append(SetupTime(resource_id=res.id, from_activity=acts[i].id,
                                            to_activity=acts[j].id, duration_min=value))
    inst.setup_times = setups
    return inst


def convert_file(path: Path, *, dataset: str, license: str | None = None) -> Instance:
    return parse_fjs_sdst(path.read_text(encoding="utf-8"), dataset=dataset,
                          instance=path.stem, license=license)


def main(argv: list[str] | None = None) -> int:
    return run_cli(parse_fjs_sdst, "Converte istanze FJSP con setup (Fattahi SDST)", argv)


if __name__ == "__main__":
    raise SystemExit(main())
