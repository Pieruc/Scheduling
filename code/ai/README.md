# P06 – Parte AI (Python)

Codice Python della parte AI: schema comune delle istanze, convertitori dei
benchmark, generatore di istanze sintetiche, Dispatcher e regole di riferimento
EDD/ATC, teacher CP-SAT e costruzione del dataset di training. Corrisponde ai
blocchi *Log & Benchmark Converters*, *Instance Generator*, *M2 Policy +
Dispatcher / Fallback*, *CP-SAT Teacher* e *Dataset Builder* di
[Spiegazione_architettura_VPP.txt](../../progetto/UML/Spiegazione_architettura_VPP.txt).

Altri documenti:

- [docs/decisioni.md](docs/decisioni.md): scelte di progetto e differenze dal contratto
- [docs/esperimenti.md](docs/esperimenti.md): registro di prove e risultati

## Stato (23 novembre 2026)

| Componente | Task del Gantt | Stato |
|---|---|---|
| Schema istanze e validatore | 3 – ProblemSpec v1 | fatto (con differenze dal contratto, vedi decisioni) |
| Convertitore FJSP (`.fjs`) | 7 – Generatore e convertitori | fatto, 337 istanze |
| Convertitore JSP (JSPLIB, Demirkol) | 7 | fatto, 242 istanze |
| Convertitori Fattahi SDST, YFJS, DAFJS (validazione di M2) | 7 / 10 – Pilot | fatti (9/12), 70 istanze, vedi E13 |
| Convertitori PSPLIB, MSLIB | 7 | da fare: serve un'estensione dello schema |
| Generatore FACTORY e PA | 7 | fatto |
| Taratura del generatore | 7 | fatto per FACTORY; PA non tarato |
| Dispatcher | 8 – Dispatcher e baseline | fatto |
| Regole EDD e ATC | 8 | fatte |
| Verifica di ammissibilità dei piani | 8 | fatta |
| Valutazione delle baseline | 8 | fatta |
| Teacher CP-SAT | CP-SAT teacher | fatto |
| Costruzione del dataset (stati, candidati, etichette, split) | Dataset construction | fatta, versione v1 |
| Feature della policy M2 | Dataset construction | fatte, 23 feature |
| Servizio HTTP del contratto B (`/optimize`, `/validate`, `/health`) | 12 – FastAPI AI service | fatto (7/12): policy M2 pubblicata più portafoglio con EDD/ATC; senza policy, fallback alle regole |
| Convertitore dei log di eventi (M1) | 11 – M1 context | fatto (8/12): 8 log, tre famiglie FACTORY, PA, SERVICES |
| Training e valutazione di M1 (quantili LightGBM + calibrazione conformale) | 11 | versione v2 (8/12) con storia, carico e ricalibrazione mobile, vedi E11 ed E12 |
| M1 nel servizio (`m1/serving.py`, `FLOWSYNC_CONTEXT_MODEL`) | 12 – FastAPI AI service | fatto (10/12): stima le durate nulle, `m1-context-2.0.0` (X12) |
| Banco di valutazione della policy (`m2/evaluate.py`) | Policy training | fatto (7/12) |
| Pilota M2 LightGBM (`m2/ranker.py`) | Policy training | fatto (7/12): −11% rispetto alla migliore regola su test, M1 superata (E9) |
| Pubblicazione della policy (`m2.ranker publish`, contratto C) | Policy training | fatto (7/12): `m2-lgbm-1.0.0` |
| Portafoglio del servizio (`dispatcher/portfolio.py`) | 12 – FastAPI AI service | fatto (7/12): −20% rispetto alla migliore regola su val (E10) |

## Installazione

Serve Python 3.11 o successivo. Da questa cartella (`Scheduling/code/ai`):

```bash
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Per il training di M1 e M2 servono anche LightGBM e scikit-learn (extra `train`,
non necessario al servizio):

```bash
.\.venv\Scripts\python.exe -m pip install -e ".[dev,train]"
```

Su macOS LightGBM ha bisogno di OpenMP: `brew install libomp`.

Per la policy M2 come rete a grafo servono PyTorch e PyTorch Geometric (extra
`gnn`). Usare Python 3.11–3.13: le versioni più nuove possono non avere ancora
PyTorch.

```bash
.venv/bin/python -m pip install -e ".[dev,train,gnn]"
```

Tutti i comandi seguenti si lanciano da `Scheduling/code/ai`. Su Windows si usa
`.\.venv\Scripts\python.exe`; altrove `.venv/bin/python`.

## Struttura

Tre pacchetti Python, uno per cartella, installati insieme da `pyproject.toml` (un solo venv).
`m1` e `m2` usano `dispatcher`; `dispatcher` non dipende da loro.

```
code/ai/
├── pyproject.toml
├── docs/                   decisioni ed esperimenti
├── dispatcher/             nucleo: tutto ciò che serve a costruire un piano
│   ├── schema.py           Unified Instance Schema (contratto D), modelli Pydantic
│   ├── validation.py       controlli di consistenza (codici di errore del contratto B.1)
│   ├── simulator.py        il Dispatcher: costruisce il piano passo per passo
│   ├── rules.py            regole EDD e ATC
│   ├── checker.py          verifica di ammissibilità di un piano
│   ├── plan.py             PlanResult (contratto B.2) e calcolo dei KPI
│   ├── objective.py        costo composto (makespan, ritardo pesato, setup)
│   ├── baselines.py        valutazione di EDD e ATC su una cartella di istanze
│   ├── generator.py        generatore di istanze, profili FACTORY e PA
│   ├── calibration.py      taratura di un profilo su istanze convertite
│   ├── converters/         benchmark FJSP (.fjs), FJSP con setup, FJSP con assemblaggio, JSP
│   ├── portfolio.py        piano più economico tra policy (con i pesi delle varianti) e regole
│   ├── service.py          servizio HTTP del contratto B (FastAPI)
│   ├── testing.py          funzioni per costruire piccole istanze nei test
│   └── tests/
├── m1/                     modello di contesto (durate stimate con intervallo)
│   ├── logs.py             convertitore dei log di eventi in osservazioni, con gli split
│   ├── history.py          feature di storia recente e di carico, solo dal passato
│   ├── model.py            feature, codifica, ContextModel (stima, salvataggio, caricamento)
│   ├── train.py            training, calibrazione conformale, valutazione con baseline
│   ├── serving.py          pubblicazione e caricamento di M1 per il servizio
│   └── tests/
└── m2/                     policy del Dispatcher
    ├── features.py         feature dei candidati, uguali in training e inferenza
    ├── teacher.py          teacher CP-SAT (OR-Tools), solo offline
    ├── dataset.py          Dataset Builder: etichette per imitazione e split
    ├── policy.py           da uno scorer (feature -> punteggi) a una Rule del Dispatcher
    ├── evaluate.py         banco di valutazione: costo dei piani contro regole e teacher
    ├── ranker.py           pilota della policy: ranker LightGBM (LambdaMART), pubblicazione
    ├── serving.py          caricatore di un modello pubblicato, usato dal servizio
    └── tests/
```

I dati prodotti (istanze generate, soluzioni del teacher, dataset) stanno in
[`dati/`](../../dati/README.md) nella radice della repo, esclusa da git.

## Dati

I dataset grezzi stanno fuori dalla repo, nella cartella `Dataset` accanto a
`Scheduling`. I test che li usano vengono saltati se la cartella non c'è
(percorso modificabile con la variabile `P06_DATASET_DIR`).

| Dataset | Cartella | Istanze | Licenza | Stato |
|---|---|---|---|---|
| TU/e Job Shop Benchmark (FJSP, JSP, ...) | `Dataset/Job_Shop_Scheduling_Benchmark_Environments_and_Instances` | 337 FJSP + 20 FJSP con setup + 50 FJSP con assemblaggio + 165 JSP usati | MIT | convertito |
| JSPLIB | `Dataset/JSPLIB` | 162 | non trovata | convertito |
| PSPLIB j30, j60, j90, j120 (modo singolo) | `Dataset/PSPLIB` | 480 + 480 + 480 + 600 | non verificata | scaricato, non convertito |
| MSLIB v2.2, set 1–5 | `Dataset/MSLIB/MSLIB_v2_2` | 13.200 + 18.002 + 23.760 + 10.000 + 78 | uso per ricerca, citare Snauwaert & Vanhoucke (EJOR 2023); nessun testo di licenza trovato | scaricato, non convertito |

Log di eventi per M1, da 4TU.ResearchData, tutti con licenza 4TU General Terms of
Use (da dichiarare nel deliverable 3). Ogni cartella ha un `SOURCE.json` con DOI,
pagina e file.

| Log | Cartella | File | Ruolo (documento "Dataset per M1 e M2") | Stato |
|---|---|---|---|---|
| Production Analysis with Process Mining Technology (Levy, 2014) | `Dataset/EventLogs/Production_Analysis_Levy2014` | `data.zip`, 1,4 MB | fabbrica: training (primo ~70% degli ordini) e validazione | scaricato, non convertito |
| BPI Challenge 2015, comuni 1–4 | `Dataset/EventLogs/BPIC15_1` … `BPIC15_4` | XES, 34–47 MB ciascuno | PA: training | scaricato, non convertito |
| BPI Challenge 2015, comune 5 | `Dataset/EventLogs/BPIC15_5` | XES, 46 MB | PA: validazione (ente mai visto) | scaricato, non convertito |
| BPI Challenge 2017 | `Dataset/EventLogs/BPIC17` | `.xes.gz`, 30 MB | servizi: training (1° semestre 2016) e validazione (2°) | scaricato, non convertito |
| Road Traffic Fine Management Process | `Dataset/EventLogs/Road_Traffic_Fines` | `.xes.gz`, 3,5 MB | test finale, usato una sola volta | scaricato, non convertito |

I file `DATA*.xml` delle pagine 4TU non sono stati scaricati: per BPI 2015 sono
copie identiche degli XES, per gli altri sono solo metadati (riportati in
`SOURCE.json`).

Taillard e Adams del repository TU/e sono le stesse istanze già presenti in
JSPLIB: per la valutazione bastano JSPLIB e Demirkol.

## Comandi

### Convertire i benchmark

```bash
# FJSP: tutte le sottocartelle (brandimarte, hurink/edata, ...)
.\.venv\Scripts\python.exe -m dispatcher.converters.fjsp "..\..\..\Dataset\Job_Shop_Scheduling_Benchmark_Environments_and_Instances\data\fjsp" ..\..\dati\converted --license MIT

# JSPLIB, con ottimi e bound noti
.\.venv\Scripts\python.exe -m dispatcher.converters.jsp ..\..\..\Dataset\JSPLIB\instances ..\..\dati\converted --dataset JSPLIB --metadata ..\..\..\Dataset\JSPLIB\instances.json

# Demirkol
.\.venv\Scripts\python.exe -m dispatcher.converters.jsp "..\..\..\Dataset\Job_Shop_Scheduling_Benchmark_Environments_and_Instances\data\jsp\demirkol" ..\..\dati\converted --license MIT

# Fattahi con setup dipendenti dalla sequenza
.\.venv\Scripts\python.exe -m dispatcher.converters.fjsp_sdst "..\..\..\Dataset\Job_Shop_Scheduling_Benchmark_Environments_and_Instances\data\fjsp_sdst\fattahi" ..\..\dati\converted --dataset fattahi_sdst --license MIT

# YFJS e DAFJS (assemblaggio, precedenze a grafo)
.\.venv\Scripts\python.exe -m dispatcher.converters.fajsp "..\..\..\Dataset\Job_Shop_Scheduling_Benchmark_Environments_and_Instances\data\fajsp" ..\..\dati\converted --license MIT
```

Output: `../../dati/converted/<dataset>/<istanza>.json`. Il comando stampa quante
istanze ha convertito e quanti errori; i file non validi non vengono scritti.

### Generare istanze

```bash
.\.venv\Scripts\python.exe -m dispatcher.generator --profile FACTORY --count 200 --seed 0 --out ..\..\dati\generated
.\.venv\Scripts\python.exe -m dispatcher.generator --profile PA --count 200 --seed 0 --out ..\..\dati\generated
```

Output: `../../dati/generated/<PROFILO>/seed-<n>.json`. Lo stesso profilo e lo stesso
seed producono sempre lo stesso file. `--seed` è il primo seed.

### Tarare un profilo

```bash
.\.venv\Scripts\python.exe -m dispatcher.calibration ..\..\dati\converted\brandimarte --profile FACTORY --out ..\..\dati\factory_brandimarte.json
.\.venv\Scripts\python.exe -m dispatcher.generator --profile-file ..\..\dati\factory_brandimarte.json --count 100 --out ..\..\dati\generated
```

La taratura restringe dimensioni, flessibilità e durate al 5°–95° percentile
delle istanze lette; scadenze, pesi e setup restano quelli del profilo di partenza.

### Valutare EDD e ATC

```bash
.\.venv\Scripts\python.exe -m dispatcher.baselines ..\..\dati\converted --csv ..\..\dati\baselines_converted.csv
.\.venv\Scripts\python.exe -m dispatcher.baselines ..\..\dati\generated --csv ..\..\dati\baselines_generated.csv --atc-k 2
```

Stampa un riassunto per dataset e regola (istanze non risolte, gap medio dal
miglior valore noto, ritardo pesato medio, tempo); il CSV ha una riga per
istanza e regola.

### Risolvere le istanze con il teacher CP-SAT

```bash
.\.venv\Scripts\python.exe -m m2.teacher ..\..\dati\generated --out ..\..\dati\teacher --time-limit 10 --workers 8
```

Output: `../../dati/teacher/<PROFILO>/seed-<n>.json`, una `TeacherSolution` per
istanza (piano, costo, lower bound, gap, costo delle regole, parametri). Le
istanze che hanno già una soluzione vengono saltate (`--overwrite` per
rifarle), quindi il comando si può interrompere e riprendere. Con 10 s per
istanza le 400 istanze generate richiedono circa un'ora. Funziona anche sui
benchmark (`..\..\dati\converted\JSPLIB`): utile per controllare gli ottimi noti.

### Costruire il dataset per la policy

```bash
.\.venv\Scripts\python.exe -m m2.dataset --instances ..\..\dati\generated --teacher ..\..\dati\teacher --out ..\..\dati\datasets --version v1
```

Output in `../../dati/datasets/v1/`: `train.csv`, `val.csv`, `test.csv` (una riga per
candidato, colonne `instance`, `step`, `label`, `teacher_rank` e le feature) e
`manifest.json` (feature, split, conteggi, hash dei file, costo del teacher e
del piano rigiocato per ogni istanza). Opzioni: `--max-gap 0.2` scarta le
soluzioni del teacher con gap più alto, `--split 0.7 0.15 0.15`,
`--split-seed`. Per leggere un file un passo alla volta:
`m2.dataset.iter_groups(path)`.

### Valutare una policy (M2)

```bash
.venv/bin/python -m m2.evaluate --split val --policy EDD ATC RANDOM --accuracy \
    --csv ../../dati/valutazioni/regole_val.csv --json ../../dati/valutazioni/regole_val.json
```

La policy costruisce nel Dispatcher il piano di ogni istanza dello split (dal manifest del
dataset, default `../../dati/datasets/v1/manifest.json`) e il piano si misura col costo composto.
I riferimenti sono EDD, ATC con k = 0,5 / 1 / 2 / 4, la migliore tra queste regole (quello che
il servizio restituisce oggi), il teacher e il suo piano rigiocato. Per ogni profilo e in totale
stampa:

- `vs <rif>`: media geometrica dei rapporti di costo per istanza, meno 1 (negativa = la policy
  costa meno); nel JSON c'è anche la mediana;
- `vince/pari`: quota di istanze in cui la policy costa meno / quanto il riferimento;
- `ms`: tempo medio per costruire un piano.

Con `--accuracy` aggiunge la quota di passi del CSV in cui lo scorer mette in cima il candidato
del teacher. Una nuova policy si aggiunge in `make_policies` di `m2/evaluate.py`; uno scorer
diventa una `Rule` con `m2.policy.rule_from_scorer`. Le scelte sono in
[docs/decisioni.md](docs/decisioni.md) §10.

Con `--model <cartella>` (ripetibile) valuta un modello salvato da `m2.ranker`; con
`--variants` controlla anche i tre piani ECONOMIC, BALANCED e FAST con i pesi del backend; con
`--portfolio` aggiunge `PORTFOLIO:<policy>`, il piano che restituirebbe il servizio (il più
economico tra policy e regole, decisione P5).

### Addestrare il pilota LightGBM (M2)

```bash
.venv/bin/python -m m2.ranker sweep --out ../../dati/modelli/m2-lgbm/sweep    # 18 configurazioni, scelta su val
.venv/bin/python -m m2.ranker train --out ../../dati/modelli/m2-lgbm/prova --num-leaves 31
```

`sweep` addestra la griglia di `SWEEP_GRID`, fa costruire a ogni modello i piani di val e indica
il migliore rispetto alla migliore regola (circa 2 minuti). Ogni modello è una cartella con
`model.txt` e `meta.json`. Il modello del pilota di M1 è `sweep/lr0.05-nl31-md20` (E9).

### Pubblicare la policy per il servizio (contratto C)

```bash
.venv/bin/python -m m2.ranker publish --model ../../dati/modelli/m2-lgbm/sweep/lr0.05-nl31-md20 \
    --version 1.0.0 --eval ../../dati/valutazioni/m1_test.json      # --status ACTIVE se non peggiore di ATC/EDD
```

Crea `../../dati/modelli/pubblicati/m2-lgbm-1.0.0/` con `model.txt`, `meta.json` (versione e
caricatore), `model_version.json` (record del contratto C con le metriche della valutazione) e
`model_version.sql` (INSERT per la tabella `model_version` del backend, da eseguire a mano). Una
versione pubblicata non si sovrascrive (decisione P7).

### Vedere dal vivo cosa riceve e decide la policy (M2)

```bash
FLOWSYNC_M2_TRACE=../../dati/tracce/m2.jsonl \
FLOWSYNC_POLICY_MODEL=../../dati/modelli/pubblicati/m2-lgbm-1.0.0 \
    .venv/bin/python -m uvicorn dispatcher.service:app --port 8000
.venv/bin/python -m m2.trace_view ../../dati/tracce/m2.jsonl       # http://localhost:8765
```

Per ogni piano costruito dalla policy: i pesi dell'obiettivo e, a ogni passo, i candidati con le 23
feature, il punteggio del modello e la scelta (decisione P9). Senza `FLOWSYNC_M2_TRACE` non si scrive
niente.

### Convertire i log di eventi per M1

```bash
.venv\\Scripts\\python.exe -m m1.logs --logs ..\\..\\..\\Dataset\\EventLogs --out ..\\..\\dati\\m1\\actuals
```

Output in `../../dati/m1/actuals/`: un `<FAMIGLIA>.csv.gz` per famiglia (FACTORY,
PA, SERVICES), una riga per osservazione con durata, feature e split
(`train`, `calib`, `val`, `test`), e `manifest.json` con hash e conteggi.
Circa un minuto e mezzo. Per i dettagli sulle durate (lavorazione o tempo di
attraversamento) e sugli split vedi `docs/decisioni.md` §9.

### Addestrare M1

Modelli v2 (scelte in `docs/decisioni.md` X7 e X11):

```bash
.venv\\Scripts\\python.exe -m m1.train --data ..\\..\\dati\\m1\\actuals --family FACTORY --out ..\\..\\dati\\m1\\models --version v2 --features base
.venv\\Scripts\\python.exe -m m1.train --data ..\\..\\dati\\m1\\actuals --family SERVICES --out ..\\..\\dati\\m1\\models --version v2
.venv\\Scripts\\python.exe -m m1.train --data ..\\..\\dati\\m1\\actuals --family PA --out ..\\..\\dati\\m1\\models --version v2 --drop resource
```

Stampa le metriche su `calib` e `val` di M1 (anche con la ricalibrazione mobile
su 30 giorni, `M1_rolling`) e delle baseline (quantili storici globali, per
attività, per attività e risorsa) e salva in
`../../dati/m1/models/<FAMIGLIA>/<versione>/` i tre modelli LightGBM
(`q10.txt`, `q50.txt`, `q90.txt`) e `model.json`. Lo split `test` (Road
Traffic Fines) entra solo con `--final-test`, da usare una volta a fine
progetto. Per stimare da Python:

```python
from pathlib import Path
from m1.model import ContextModel
m = ContextModel.load(Path("../../dati/m1/models/FACTORY/v2"))
m.estimate([{"activity": "Packing", "resource": "Packing", "quantity": 20,
             "position": 5, "case_start": "2012-03-01T08:00:00"}])
# [Estimate(value=..., low=..., high=...)] in minuti
m.recalibrate(durate_recenti)  # righe con le stesse feature e duration_min
```

Le feature di storia e carico (`hist_*`, `open_cases`, `res_open`) vanno passate
nelle righe; se mancano la stima resta possibile ma meno precisa.

### Usare i moduli da Python

```python
from pathlib import Path
from dispatcher.schema import Instance
from dispatcher.generator import FACTORY, generate_instance
from dispatcher.rules import solve_atc
from dispatcher.checker import check_plan

inst = Instance.model_validate_json(Path("../../dati/converted/brandimarte/Mk01.json").read_text("utf-8"))
inst = generate_instance(FACTORY, seed=42)

result = solve_atc(inst)                       # PlanResult (contratto B.2)
print(result.status, result.kpis)
print(check_plan(inst, result.assignments))    # [] = piano ammissibile
```

Per scegliere le mosse con un decisore diverso (la futura policy M2):

```python
from dispatcher.simulator import Dispatcher

disp = Dispatcher(inst)
while not disp.done:
    candidates = disp.candidates()    # mosse lecite del passo corrente
    disp.apply(candidates[0])         # qui sceglie la policy
```

## Test

```bash
.\.venv\Scripts\python.exe -m pytest -q
```

I test stanno accanto al codice: `dispatcher/tests/` e `m2/tests/`. Si lanciano tutti da
`code/ai`; per un solo pacchetto: `pytest m2/tests`.

Al 23 novembre: 97 test, tutti passati (circa 3 minuti). Comprendono la conversione di tutti i
file reali, la verifica di ammissibilità dei piani su benchmark e istanze
generate, e un controllo che nessun makespan scenda sotto i limiti noti di JSPLIB.

Al 7 dicembre, dopo la divisione in tre pacchetti: 108 test. Senza la cartella `Dataset` 6 sono
saltati. Con il banco, il pilota e l'integrazione nel servizio (fase 3): 142 test, 6 saltati. `m2/tests/test_teacher.py::test_never_worse_than_dispatching_rules[PA]` fallisce circa
una volta su tre: il lower bound di CP-SAT supera il costo del piano, probabilmente per i
coefficienti interi dell'obiettivo (`teacher.py`, `SCALE`) e per i risultati non ripetibili con più
thread. Il problema c'era già prima dello spostamento.

## Servizio HTTP (contratto B)

`dispatcher/service.py` espone `/optimize`, `/validate` e `/health` per il backend. Con la
variabile `FLOWSYNC_POLICY_MODEL` che indica un modello pubblicato, il servizio carica la policy
M2 all'avvio e `/optimize` restituisce il piano più economico, secondo gli `objective_weights`
della richiesta, tra quelli della policy (pesi della richiesta e delle tre varianti del backend) e
quelli di EDD e ATC con k = 0,5 / 1 / 2 / 4 (decisioni P5–P8):

- vince la policy: `status = OK`, `solver = POLICY`, `model_versions.policy` con la versione;
- vince una regola: `status = OK`, `solver = ATC` o `EDD`, con un warning;
- la policy va in errore: `status = FALLBACK`, `fallback_reason = ERROR`.

`confidence` resta nullo e `min_confidence` non si applica (P6). Senza policy `/optimize` risponde
`status = FALLBACK` col piano della regola migliore; `/health` mostra in `models_loaded` la
versione caricata. Con la variabile `FLOWSYNC_CONTEXT_MODEL` che indica un M1 pubblicato, le
durate nulle sono stimate da M1 col modello del `domain_profile` e compaiono in
`context_adjustments` con `source = M1_ESTIMATE`, `value`, `low`, `high` e `uncertainty`
(decisione X12); senza M1, o per un profilo senza modello, con la media degli altri modi
dell'attività (o 60 minuti) e `source = DEFAULT_ESTIMATE`. Pubblicare M1:

```bash
.\.venv\Scripts\python.exe -m m1.serving publish --models ..\..\dati\m1\models --model-version v2 --out ..\..\dati\modelli\m1-context --version m1-context-2.0.0
```

`options.solver` (`ATC` | `EDD`) è un'estensione del contratto per chiedere una regola precisa:
il backend la usa per le baseline mostrate accanto ai tre piani.

```bash
pip install -e ".[dev,service]"
uvicorn dispatcher.service:app --port 8000           # documentazione su http://localhost:8000/docs
FLOWSYNC_POLICY_MODEL="$(cd ../../dati/modelli/pubblicati/m2-lgbm-1.0.0 && pwd)" \
    uvicorn dispatcher.service:app --port 8000       # con la policy M2 (servono anche ".[train]")
FLOWSYNC_CONTEXT_MODEL="$(cd ../../dati/modelli/m1-context && pwd)" \
FLOWSYNC_POLICY_MODEL="$(cd ../../dati/modelli/pubblicati/m2-lgbm-1.0.0 && pwd)" \
    uvicorn dispatcher.service:app --port 8000       # con M1 e M2
```

Con la variabile `FLOWSYNC_AI_SERVICE_KEY` impostata, ogni chiamata deve avere l'header
`X-Service-Key` uguale (`/health` resta libero). Test: `dispatcher/tests/test_service.py`,
`dispatcher/tests/test_portfolio.py`, `m1/tests/test_serving.py` e, con un modello vero, `m2/tests/test_ranker.py`.
