# Dati

Dati prodotti e scaricati per la parte AI. Tutto il contenuto di questa cartella è escluso da git
(dimensioni e licenze), tranne questo file, il modello M1 pubblicato in `modelli/m1-context/` (decisione X13) e la policy M2
pubblicata in `modelli/pubblicati/m2-lgbm-1.0.0/` (decisione P9): servono al servizio per la demo. I comandi che li producono sono in
[`code/ai/README.md`](../code/ai/README.md) e si lanciano da `code/ai`.

| Cartella | Contenuto | Prodotta da |
|---|---|---|
| `generated/<PROFILO>/seed-<n>.json` | istanze sintetiche FACTORY e PA | `python -m dispatcher.generator` |
| `teacher/<PROFILO>/seed-<n>.json` | soluzioni CP-SAT delle istanze generate | `python -m m2.teacher` |
| `datasets/<versione>/` | dataset per la policy M2 (`train.csv`, `val.csv`, `test.csv`, `manifest.json`) | `python -m m2.dataset` |
| `modelli/m2-lgbm/<nome>/` | modelli LightGBM della policy (`model.txt`, `meta.json`); `sweep/` con la griglia e `sweep.json` | `python -m m2.ranker` |
| `modelli/pubblicati/m2-lgbm-<versione>/` | policy pubblicate per il servizio (`FLOWSYNC_POLICY_MODEL`): modello, `meta.json` con il caricatore, record e INSERT del contratto C; `m2-lgbm-1.0.0` **in git** | `python -m m2.ranker publish` |
| `valutazioni/` | risultati del banco di valutazione (CSV per istanza, JSON con le metriche) | `python -m m2.evaluate` |
| `converted/<dataset>/` | benchmark convertiti nello schema delle istanze | `python -m dispatcher.converters.fjsp`, `...jsp` |
| `teacher_bench/<dataset>/` | soluzioni CP-SAT dei benchmark di validazione senza valori noti (riferimento per M2) | `python -m m2.teacher` |
| `m1/actuals/` | osservazioni dei log di eventi per M1 (`<FAMIGLIA>.csv.gz`, `manifest.json`) | `python -m m1.logs` |
| `m1/models/<FAMIGLIA>/<versione>/` | modelli M1 (`q10.txt`, `q50.txt`, `q90.txt`, `model.json`) | `python -m m1.train` |
| `modelli/m1-context/` | M1 pubblicato per il servizio (`meta.json` e una cartella per famiglia), **in git** | `python -m m1.serving publish` |

I dataset grezzi dei benchmark (cartella `Dataset/`) restano accanto alla repo, fuori da
`Scheduling/`: i test che li usano li cercano lì, o nel percorso della variabile `P06_DATASET_DIR`.

La versione v1 (400 istanze, soluzioni del teacher, dataset v1) arriva dall'archivio
`flowsync_ai_data_v1`. Gli sha256 dei CSV sono in `datasets/v1/manifest.json`. Non rigenerare il
teacher se servono risultati confrontabili: CP-SAT con più thread non è deterministico. Il dataset
invece si ricostruisce identico da `generated/` e `teacher/`.
