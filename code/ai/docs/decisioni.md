# Decisioni di progetto – parte AI

Scelte prese durante lo sviluppo, con il motivo. Le voci segnate **da
concordare** toccano i contratti condivisi in
[CONTRATTI_API.md](../../../CONTRATTI_API.md) e vanno confermate con il resto del
gruppo.

## 1. Schema delle istanze (contratto D)

**D1 – Un solo schema, scritto come modelli Pydantic.** Le istanze convertite,
quelle generate e in futuro la ProblemSpec usano gli stessi modelli
(`schema.py`). Pydantic controlla la forma del documento; i controlli di
consistenza stanno a parte (`validation.py`) e usano i codici di errore del
contratto B.1, così potranno servire l'endpoint `/validate`.

**D2 – Tempi interi in minuti, ID come stringhe opache.** Come da contratto.
Gli ID generati dai convertitori sono `M1…Mn` per le macchine (con zeri a
sinistra se servono, così l'ordine alfabetico è quello numerico), `J1…` per i
job e `J1-O1…` per le attività. Nei file job shop le macchine partono da 0:
la macchina 0 diventa `M1`.

**D3 – Differenze dal contratto v1** (*da concordare*):

| Modifica | Motivo |
|---|---|
| `jobs[].due_min` può essere nullo | i benchmark classici non hanno scadenze |
| `resources[].availability` può essere nulla (= sempre disponibile) | i benchmark non hanno calendari |
| nuovo codice di errore `DUPLICATE_ID` | gli altri controlli presuppongono ID unici |
| `source.best_known.lower_bound` | serve a calcolare il gap quando l'ottimo non è noto |
| `objective_weights` anche nell'istanza | il generatore estrae pesi casuali per ogni istanza |

**D4 – Estensioni necessarie per PSPLIB e MSLIB** (*da concordare, non
ancora fatte*). Lo schema attuale non le può rappresentare:

- PSPLIB: un'attività usa più risorse insieme, ognuna in una certa quantità.
  Proposta: lista `quantities` nel modo, della stessa lunghezza di
  `resource_ids`, con 1 come valore di default.
- MSLIB: un'attività chiede un numero di persone per competenza, con un
  livello minimo. Proposta: lista di fabbisogni `{competenza, persone, livello}`
  nell'attività e livello per competenza nelle risorse.

Entrambi i campi sarebbero facoltativi, così le istanze esistenti restano valide.

**D5 – Setup elencati coppia per coppia.** Lo schema vuole una voce per ogni
coppia di attività su ogni risorsa. Con il generatore si arriva a 3208 voci e
456 KB per una sola istanza. Una matrice per famiglie di attività sarebbe molto
più compatta (*proposta da concordare*).

## 2. Convertitori

**C1 – I dati grezzi stanno fuori da git.** I dataset sono in `Dataset/`
accanto alla repo; nella repo vanno solo i convertitori. `ai/data/`, dove
finiscono le istanze convertite e generate, è esclusa da git. Motivo:
dimensioni e licenze non verificate.

**C2 – Un file non valido non viene scritto.** Ogni istanza convertita passa
dal validatore; se fallisce viene segnalata e saltata.

**C3 – `best_known` solo da fonti citabili.** I valori noti vengono letti da
`instances.json` di JSPLIB, non scritti a mano. Per FJSP e Demirkol
`best_known` resta vuoto finché non si trova una fonte.

**C4 – PSPLIB solo a modo singolo.** Il multi-modo non è stato scaricato:
introduce risorse non rinnovabili (un budget che si consuma sull'intero
progetto), che lo schema non prevede. Le alternative di esecuzione sono già
coperte dalle istanze FJSP. `dataset.txt` va corretto di conseguenza.

**C5 – Fattahi SDST: setup solo dove servono** (9 dicembre 2026). Il file ha, per ogni
macchina, una matrice completa di setup tra tutte le operazioni. Si scrivono solo i setup
maggiori di zero tra due operazioni diverse che possono entrambe andare su quella macchina: le
altre coppie non possono mai essere consecutive lì. La diagonale è ignorata. Semantica come nel
repository TU/e: nessun setup prima della prima operazione di una macchina, che è anche quella
del Dispatcher e del teacher.

**C6 – YFJS e DAFJS: un job per componente del grafo.** Le precedenze formano alberi di
assemblaggio, non catene. Il repository TU/e spezza i job ad ogni ramo; qui un job è una
componente connessa del grafo (un prodotto con i suoi componenti), che è il significato di
commessa in FlowSync. Le attività tengono il numero dell'operazione nel file (`J2-O15`).

## 3. Generatore

**G1 – Riproducibile.** Un'istanza dipende solo da profilo e seed, così ogni
dataset di training si può ricostruire.

**G2 – Due profili.**

- `FACTORY`: macchine con 1–3 alternative per attività, catene di attività per
  job, setup tra famiglie di attività nella metà delle istanze.
- `PA`: persone con 1–3 competenze, ogni attività svolgibile da chiunque abbia
  la competenza richiesta, pratiche con rami paralleli (25%), nessun setup,
  ritardo più importante del makespan nei pesi.

I valori degli intervalli sono scelti dal gruppo, non ricavati da dati reali.
Sono piccoli di proposito: le istanze di training devono poter essere risolte
da CP-SAT all'ottimo in tempi brevi.

**G3 – Pesi degli obiettivi casuali.** Estratti da una distribuzione di
Dirichlet per profilo; il peso del setup è 0 nelle istanze senza setup. Così lo
stesso modello impara combinazioni diverse di obiettivi.

**G4 – Scadenze calcolate dal carico** (17 novembre, sostituisce la versione
precedente). Formula:

> scadenza = rilascio + cammino critico del job + s × makespan stimato

con il makespan stimato pari al massimo tra carico medio per risorsa e job più
lungo, e `s` estratto da `due_slack` (FACTORY 0–0,6, PA 0–0,4). La versione
precedente usava solo il cammino critico del job e ignorava la coda sulle
risorse condivise: con EDD il ritardo risultava zero nel 61% delle istanze
FACTORY e nel 79% delle PA, che quindi non insegnavano nulla sul ritardo.
Misure in [esperimenti.md](esperimenti.md), voce E4. Un test fallisce se le
istanze senza ritardo tornano sopra il 30%.

**G5 – Taratura parziale.** La taratura modifica solo ciò che i benchmark
contengono davvero (dimensioni, flessibilità, durate). Il profilo PA non è
tarato: i log BPIC sono previsti a dicembre (task 11) e MSLIB non è convertito.

## 4. Dispatcher e regole

**R1 – Ammissibile per costruzione.** Il Dispatcher propone solo mosse lecite
(attività pronta, modo, inizio più anticipato); chi decide sceglie tra queste.
Lo stesso meccanismo servirà alla policy M2.

**R2 – Insieme di candidati attivo.** Si propongono solo i candidati che
iniziano prima della fine più anticipata tra tutti (insieme di conflitto di
Giffler-Thompson): un candidato che parte più tardi lascerebbe una risorsa
ferma senza motivo. Con `candidates(active_only=False)` si ottengono tutti.

**R3 – Accodamento senza inserimento.** Su ogni risorsa le attività vengono
accodate dopo l'ultima, mai inserite in un intervallo libero precedente.
È la scelta usuale per il dispatching; si perde un po' di qualità rispetto a
CP-SAT.

**R4 – Setup anticipabili.** Il setup si esegue sulla risorsa appena libera,
prima dell'attività, anche se l'attività aspetta ancora un predecessore.

**R5 – Ritardo massimo non gestito nelle scelte.** `max_lag_min` non guida il
Dispatcher; se a fine piano risulta violato, il piano è dichiarato INFEASIBLE.
Oggi nessuna istanza contiene questo vincolo.

**R6 – Verifica indipendente.** `checker.py` ricontrolla ogni piano senza
riusare il codice del Dispatcher, così un errore lì non si ripete anche qui.
Se la verifica fallisce il risultato è INFEASIBLE: il contratto B.2 garantisce
che un piano OK sia sempre ammissibile. Limite: i setup sono controllati solo
sulle risorse con capacità 1.

**R7 – Regole e spareggi.**

- EDD: scadenza del job più vicina. Senza scadenze diventa "prima chi finisce prima".
- ATC: indice (peso ÷ durata) × exp(−margine ÷ (k × durata media residua)),
  con margine = scadenza − (fine + lavoro minimo che resta nel job). Senza
  scadenze diventa peso ÷ durata. `k` di default 2. La regola sceglie
  l'attività; il modo è quello che finisce prima, e l'indice di ogni attività
  si calcola su quel modo. Confrontare tutti i modi tra loro premiava quelli
  che finiscono più tardi (correzione del 17 novembre, esperimento E5).
- A parità di priorità vince chi finisce prima, poi l'ordine dell'istanza:
  i risultati sono deterministici.

**R8 – KPI.** Calcolati come nel contratto B.2. I tempi partono da 0; il
ritardo conta solo i job con scadenza; l'utilizzo è il tempo di lavorazione
diviso (capacità × makespan), setup esclusi.

## 5. Teacher CP-SAT

**T1 – Obiettivo composto.** Per confrontare piani di solutori diversi serve un
solo numero: `costo = Σ w_k × KPI_k ÷ scala_k` su makespan, ritardo pesato e
setup, con `w_k` = `objective_weights` dell'istanza (benchmark: solo makespan).
Le scale dipendono solo dall'istanza, così lo stesso piano ha sempre lo stesso
costo: lower bound del makespan; somma dei pesi dei job con scadenza × durata
media; numero di attività × setup medio (`objective.py`). Alternativa scartata:
normalizzare sul piano di ATC, che rende il costo dipendente da un'euristica e
instabile quando ATC ha ritardo nullo. **Da concordare**: il contratto B non
dice come si combinano i pesi degli obiettivi.

**T2 – Modello.** Stessi vincoli del Dispatcher: un intervallo opzionale per
modo eseguibile (esattamente uno scelto), NoOverlap per capacità 1, Cumulative
per capacità > 1, buchi tra le finestre di disponibilità come intervalli fissi.
In più gestisce `max_lag_min`, che il Dispatcher non sa rispettare. I setup
dipendenti dalla sequenza usano un vincolo Circuit per risorsa e valgono solo
con capacità 1, come nel controllo dei piani (R6).

**T3 – Hint dalle regole.** Il miglior piano tra EDD, ATC k = 1 e ATC k = 2 è
passato a CP-SAT come soluzione di partenza. Garantisce un piano almeno buono
quanto le regole anche quando il tempo finisce, e fa partire la ricerca da una
soluzione ammissibile. L'orizzonte del modello è sempre ≥ makespan dell'hint.

**T4 – Compattazione.** Se il makespan non è nell'obiettivo, CP-SAT può
lasciare attività in attesa senza motivo. Il piano viene compattato a sinistra
mantenendo modi e ordine sulle risorse: il costo non peggiora e il Dataset
Builder vede un ordine di scelta più pulito. Solo con capacità 1; se il piano
compattato viola un vincolo si tiene l'originale.

**T5 – Tempo e determinismo.** Default 10 s per istanza e 8 thread. Con più
thread CP-SAT non è deterministico: due esecuzioni possono dare piani diversi
quando l'ottimo non è dimostrato. Per riproducibilità le soluzioni si salvano
su disco (un JSON per istanza, con parametri e versione di OR-Tools) e il
dataset si costruisce da quelle; con `--workers 1` il risultato è ripetibile.

**T6 – Gap.** Il gap riportato è quello di CP-SAT tra soluzione e lower bound
dimostrato. Con i setup il lower bound è debole: un gap alto non vuol dire per
forza una soluzione cattiva (vedi E6).

## 6. Dataset per la policy M2

**S1 – Etichette per imitazione.** Il piano del teacher viene rigiocato nel
Dispatcher. A ogni passo l'etichetta 1 va al candidato dell'attività che il
teacher fa iniziare per prima tra quelle candidate, col modo del teacher (se
non è tra i candidati, quello che finisce prima). Così le etichette stanno
sempre tra le mosse che la policy vedrà online, e il piano rigiocato misura il
massimo raggiungibile da un imitatore perfetto (`replay_cost` nel manifest).
Alternativa scartata: usare direttamente gli inizi del teacher, che possono
non corrispondere a nessun candidato del Dispatcher (risorse accodate, insieme
attivo).

**S2 – Un gruppo per passo.** Ogni passo è una query di ranking: più righe
(candidati), una sola con etichetta 1. Formato pensato per ranker listwise o
pairwise (LightGBM `lambdarank`, rete con softmax sui candidati). La colonna
`teacher_rank` dà anche l'ordine completo del teacher tra i candidati.

**S3 – Feature senza scala.** Tempi divisi per la durata media residua e
misurati dall'istante di decisione; ranghi normalizzati tra i candidati; pesi
degli obiettivi come feature di stato (il modello deve adattarsi ai pesi,
architettura §7). Le feature sono calcolate da `features.py`, che userà anche
la policy online: training e inferenza vedono gli stessi numeri.

**S4 – Split per istanza.** Train/validation/test 70/15/15, deciso dallo
sha256 di seme e nome dell'istanza: mai passi della stessa istanza in split
diversi, e aggiungere istanze non sposta quelle già assegnate.

**S5 – Versioni.** Ogni dataset sta in `data/datasets/<versione>/` con
`manifest.json` (sorgenti, filtri, split, descrizione delle feature, conteggi,
sha256 dei CSV, una riga per istanza con costo del teacher, delle regole e del
rigiocato). Una versione esistente non si sovrascrive senza `--overwrite`.

## 7. Non ancora gestito

- `fixed_assignments` (attività congelate per la rischedulazione): presenti
  nella ProblemSpec, assenti nello schema delle istanze e nel Dispatcher.
- `horizon` e `options` della ProblemSpec: non usati.
- Durate nulle (da stimare con M1): i modi senza durata vengono ignorati dal
  Dispatcher.
- Stati fuori dalla traiettoria del teacher: il dataset contiene solo gli stati
  che si incontrano seguendo il teacher. Quando la policy sbaglia finisce in
  stati mai visti. Soluzione prevista dopo il primo modello: DAgger (far
  scegliere la policy, chiedere al teacher la mossa giusta da quegli stati e
  aggiungerli al dataset).
- Setup su risorse con capacità > 1: ignorati dal teacher e dal controllo.

## 8. Struttura del codice

**K1 – Tre pacchetti: `dispatcher`, `m1`, `m2`** (7 dicembre 2026, sostituisce il pacchetto unico
`p06_ai`). Il codice AI sta in `code/ai/` diviso in una cartella per parte, ognuna un pacchetto
Python con i suoi test:

| Pacchetto | Contenuto | Dipende da |
|---|---|---|
| `dispatcher` | schema e validazione, simulatore (ex `dispatcher.py`, ora `simulator.py`), regole EDD/ATC, checker, KPI e costo composto, generatore, taratura, convertitori, baseline, servizio HTTP | – |
| `m1` | modello di contesto (da fare) | `dispatcher` |
| `m2` | feature dei candidati, teacher CP-SAT, Dataset Builder, poi training e policy | `dispatcher` |

Motivo: M1, M2 e il Dispatcher hanno responsabili e cicli di vita diversi (il Dispatcher serve
online, teacher e dataset solo offline). Separarli rende esplicite le dipendenze: il nucleo non
importa i modelli, i modelli importano il nucleo. Il servizio sta nel nucleo perché oggi usa solo
le regole; quando userà M1 e M2 li caricherà come modelli pubblicati (contratto C).

Un solo `pyproject.toml` e un solo venv per i tre pacchetti, così le versioni delle dipendenze
sono le stesse in training e in inferenza. I test sono importati con `--import-mode=importlib`
(file con lo stesso nome in cartelle diverse); le funzioni per costruire istanze nei test
stanno in `dispatcher/testing.py`. I dati prodotti si sono spostati in `dati/` nella radice
della repo.

Verifica: il dataset v1 ricostruito col codice spostato ha gli stessi sha256 del manifest.

I nomi dei moduli negli esperimenti fino al 23 novembre (`p06_ai.*`) sono quelli di allora:
`p06_ai.teacher` è ora `m2.teacher`, `p06_ai.dataset` è `m2.dataset`, gli altri sono in
`dispatcher`.

## 9. Modello di contesto M1

Codici X (conteXt), per non confonderli con i C dei convertitori.

**X1 – Cosa stima.** M1 stima la durata di un'attività *prima* di pianificare (stadio
`CONTEXT` del contratto B), con un intervallo: mediana (`value`) e intervallo calibrato
(`low`, `high`), come il campo `estimate` del contratto. Le feature sono solo quelle note prima
del piano: tipo di attività, risorsa del modo, attributi del caso (`category`, `variant`,
`quantity`), posizione dell'attività nel caso, ripetizioni della stessa attività, giorno e ora
di inizio del caso. Inizio e fine dell'attività non sono feature: servono solo a calcolare la
durata e lo split. Nella ProblemSpec queste feature arrivano da `activities[].features`
(`activity_type`, `category`, `variant`, `quantity`), dal modo, dall'ordine nel job e dal
rilascio del job (*da collegare nel servizio, task 12–13*).

**X2 – Due tipi di durata.** Dipende da cosa registra il log:

| Tipo | Log | Durata |
|---|---|---|
| `PROCESSING` | Production Analysis (Levy) | fine − inizio del rapporto di lavoro |
| `PROCESSING` | BPI 2017, attività `W_` | somma dei tratti attivi tra start/resume e suspend/complete; item interrotti (`ate_abort`, `withdraw`) scartati |
| `LEAD_TIME` | BPI 2015, Road Traffic Fines | tempo dal completamento del passo precedente dello stesso caso (attesa compresa) |

I log della PA hanno solo i completamenti, a granularità di giorno: il tempo di lavorazione non
si può ricavare, quindi per la PA M1 stima il tempo di attraversamento dei passi, che è anche
l'unità con cui si pianificano le pratiche. Nel log Levy `Report Type` (S, D, B) è tenuto come
feature `variant` senza interpretarlo: il significato non è documentato nel file.

**X3 – Tre famiglie, un modello per famiglia.** FACTORY (Levy), PA (BPI 2015, Road Traffic
Fines), SERVICES (BPI 2017). Unità di misura e attività sono diverse, quindi un modello unico
non avrebbe senso.

**X4 – Split.** Quelli del documento "Dataset per M1 e M2", sempre per caso: Levy primo 70% dei
casi (per inizio) in training e il resto in validazione; BPI 2015 comuni 1–4 in training e
comune 5 in validazione; BPI 2017 casi del primo semestre 2016 in training e del secondo in
validazione (i casi del 2017 sono scartati); Road Traffic Fines è il test finale. In più l'ultimo
15% dei casi di training di ogni famiglia diventa `calib`, usato solo per la calibrazione.

**X5 – Modello.** Tre regressori quantile LightGBM (10°, 50°, 90°) su `log(1 + minuti)`, con le
categorie native di LightGBM; i quantili vengono riordinati perché non si incrocino. Poi
calibrazione conformale (CQR, Romano et al. 2019) su `calib` per una copertura dell'80%. Un
valore mai visto (risorsa nuova, attività nuova) diventa mancante: la stima resta possibile.
Iperparametri fissi in `m1/train.py` (`PARAMS`), senza ricerca: è la prima versione.

**X6 – Baseline.** M1 si confronta con quello che userebbe un pianificatore senza modello: i
quantili storici globali, per attività e per attività e risorsa (con ripiego se un gruppo ha meno
di 5 osservazioni), calibrati allo stesso modo.

**X7 – PA senza la risorsa.** Gli identificativi dei dipendenti cambiano da un comune all'altro
(78% delle osservazioni del comune 5 ha una risorsa mai vista): con la risorsa il modello impara
abitudini dei singoli comuni e sul comune nuovo l'intervallo copre solo il 67%. Il modello PA v1
è addestrato con `--drop resource` (vedi E11).

**X8 – Ricalibrazione periodica** (*da fare nel servizio*). In BPI 2017 le durate del secondo
semestre sono più brevi (mediana da 12,9 a 8,2 minuti) e un quarto delle osservazioni ha
operatori nuovi: con il margine calcolato sul primo semestre la copertura scende al 65%.
Ricalcolando il margine sull'ultimo mese disponibile torna al 77%. In produzione il margine va
ricalcolato periodicamente sulle durate reali più recenti (vista `v_activity_actuals`).

**X9 – Storia recente e carico** (8 dicembre 2026, `m1/history.py`). Per ogni osservazione,
all'inizio del suo caso e solo con le osservazioni dello stesso log già finite: mediana del
log della durata delle ultime 50 della stessa attività (con il loro numero), delle ultime 20 della
coppia attività e risorsa, delle ultime 200 del log; casi aperti e attività in corso sulla stessa
risorsa. "Stesso log" vuol dire stessa organizzazione: il comune 5 costruisce la sua storia dai
propri dati. Così il modello segue i cambiamenti del processo e, per un operatore o un ente
nuovo, ripiega sull'attività invece di sbagliare. In produzione si calcolano da
`v_activity_actuals` e dai lavori aperti. Nella PA la risorsa resta fuori come categoria (X7) ma
entra nella storia della coppia attività e risorsa, che è calcolata dentro il comune.

**X10 – Ricalibrazione mobile** (`ContextModel.recalibrate`, `m1.train.rolling_margins`). Il
margine conformale si ricalcola sulle durate finite negli ultimi 30 giorni (almeno 50, altrimenti
resta quello di calibrazione). Nella valutazione è la metrica `M1_rolling`: il margine di ogni
giorno usa solo osservazioni finite prima dell'inizio del caso.

**X11 – Feature per famiglia nella v2.** FACTORY usa le feature della v1 (`--features base`):
con 225 casi la storia non aiuta (MAE 95,6 contro 93,4). SERVICES e PA usano anche storia e
carico (`--features full`, default). Vedi E12.

**X12 – M1 nel servizio** (10 dicembre 2026, `m1/serving.py`). Come la policy (P7): `python -m
m1.serving publish` copia i modelli di una versione di training, uno per famiglia, in una cartella
con `meta.json` (`loader = "m1.serving:load_context"`); il servizio la carica all'avvio se
`FLOWSYNC_CONTEXT_MODEL` la indica, senza importare `m1` (K1). M1 stima solo i modi con
`duration_min` nullo, col modello del `domain_profile`; le feature vengono da
`activities[].features` (`activity_type`, `category` o `material`, `variant`, `quantity` o
`batch_size`, e se presenti `hist_*`, `open_cases`, `res_open`), dalla risorsa del modo,
dall'ordine dell'attività nel job e da orizzonte più rilascio. In `context_adjustments`:
`source = M1_ESTIMATE`, `value` (mediana, almeno 1 minuto), `low` e `high` (intervallo calibrato,
*estensione del contratto*) e `uncertainty` = metà dell'ampiezza; `model_versions.context` e
`timing_ms.context` riportano versione e tempo. M1 non ferma mai la pianificazione: senza modello
per il profilo o in caso di errore resta la stima di default (`DEFAULT_ESTIMATE`) con un warning.

*Da concordare col backend:* oggi la ProblemSpec del backend non ha `features` e ha sempre le
durate dichiarate, quindi M1 non interviene. Servono (a) durata nulla quando il pianificatore non
la conosce, (b) almeno `activity_type` (nome dell'attività) e `quantity` tra le feature. I modelli
pubblicati sono addestrati sui log pubblici: con i nomi di attività e risorse di un'azienda nuova
le categorie sono sconosciute e la stima si appoggia a quantità, posizione e storia. In esercizio
M1 va riaddestrato sulle durate reali dell'azienda (`v_activity_actuals`).

**X13 – Il modello M1 pubblicato è in git, per la demo** (10 dicembre 2026). Eccezione a P3:
`dati/modelli/m1-context/` (`m1-context-2.0.0`, 14 MB di testo: tre modelli LightGBM e un
`model.json` per famiglia, più `meta.json`) è versionata, così chi clona la repo avvia il servizio
con M1 senza rigenerare i dati. Il resto di `dati/` resta fuori. Ogni versione in più pesa sulla
storia della repo per sempre: le versioni successive vanno nello storage dei modelli previsto
dall'architettura (o in una release di GitHub), e questa eccezione va rivista dopo la demo.

**P9 – Anche la policy M2 pubblicata è in git, per la demo** (15 dicembre 2026). Come X13 per M1:
`dati/modelli/pubblicati/m2-lgbm-1.0.0/` (604 KB: `model.txt`, `meta.json` e il record del contratto C)
è versionata. Senza, chi clona la repo avvia il servizio senza policy: risponde in `FALLBACK` con ATC o
EDD e i piani della demo non sono firmati `POLICY`. Le altre versioni, lo sweep e i dataset restano
fuori; anche questa eccezione va rivista dopo la demo, insieme a X13.

## 10. Valutazione della policy M2

**V1 – Si misura il piano, non la mossa** (7 dicembre 2026). Una policy si valuta facendola giocare
nel Dispatcher su ogni istanza dello split e misurando il costo composto del piano finito
(`m2/evaluate.py`), lo stesso numero del teacher (T1) e del servizio. L'accuratezza top-1 sul CSV
(quante volte il candidato del teacher è in cima) si calcola anche, ma è secondaria: un errore
all'inizio del piano pesa più di molti errori alla fine, e due mosse diverse possono portare a
piani di costo uguale.

**V2 – La soglia è la migliore regola, non ATC.** Il riferimento principale è `BEST_RULE`, il piano
più economico tra EDD e ATC con k = 0,5 / 1 / 2 / 4: è quello che `/optimize` restituisce oggi
come metodo di riserva. Una policy che batte solo ATC con k = 2 peggiorerebbe il servizio. I k sono
copiati da `dispatcher/service.py` per non far dipendere il banco da FastAPI; un test controlla
che restino uguali.

**V3 – Media geometrica dei rapporti.** Il confronto con un riferimento è la media geometrica,
sulle istanze, di costo policy / costo riferimento, meno 1; si riportano anche la mediana e le
quote di vittorie e pareggi (differenza sotto 1e-6). La media aritmetica delle differenze relative
è stata scartata: su val, ATC risultava +135% rispetto al teacher per colpa di tre istanze PA in
cui il teacher costa meno di 0,13 e ATC 10–20 volte tanto, mentre la mediana è +36% (E8). La media
geometrica è simmetrica (2× peggio e 2× meglio si compensano) e nessuna istanza la domina. È il
valore da scrivere in `gap_vs_cp_sat` e simili del contratto C.

**V4 – Val per scegliere, test una volta.** Iperparametri, epoche e confronti tra modelli si
decidono su val; test si usa per il verdetto di una milestone, non per scegliere.

**V5 – Criterio di M1** (confermato il 7 dicembre 2026, prima di vedere i risultati della policy):
il pilota passa se su test (a) non produce piani non ammissibili, (b) la media geometrica del costo
rispetto a `BEST_RULE` è negativa, (c) costa meno di `BEST_RULE` in più della metà delle istanze.

## 11. Pilota della policy M2: LightGBM

**P1 – LambdaMART sulle etichette del teacher** (7 dicembre 2026). Il pilota è un ranker LightGBM
`lambdarank` (`m2/ranker.py`): un gruppo per passo, etichetta 1 sul candidato del teacher (S1–S2),
le 23 feature di `features.py`. Il training si ferma quando l'NDCG@1 su val non sale per 100
alberi. Parametri fissi: `lambda_l2 = 1`, `feature_fraction = 0.9`, seme 0, `deterministic`. È la
baseline e la rete di sicurezza della GNN: se la GNN non la batte, in esercizio va questo.

**P2 – Configurazione scelta sul costo dei piani di val.** Griglia di 18 combinazioni
(`learning_rate` 0,02 / 0,05 / 0,1, `num_leaves` 15 / 31 / 63, `min_data_in_leaf` 20 / 100). Per
ognuna il modello costruisce i piani di val e si sceglie la media geometrica più bassa rispetto
alla migliore regola, poi la quota di vittorie (V1, V4). Scelta: `learning_rate` 0,05,
`num_leaves` 31, `min_data_in_leaf` 20 (170 alberi). Le 18 configurazioni stanno tutte tra −7% e
−12%: con 64 istanze le differenze tra loro sono nel rumore, il modello non è sensibile ai
parametri (E9).

**P3 – Formato del modello.** Una cartella con `model.txt` (LightGBM) e `meta.json` (parametri,
versione e sha256 del dataset, nomi delle feature, alberi, metriche su val, importanza, sha256 del
modello). Al caricamento le feature salvate devono coincidere con `FEATURE_NAMES`, altrimenti il
modello è rifiutato. I modelli stanno in `dati/modelli/` (fuori da git); per il servizio si
pubblicano con `m2.ranker publish` (P7).

**P4 – Previsione a un thread.** A ogni passo i candidati sono pochi (7–13 in media): più thread
costano più del calcolo. Su test un piano costa in media 9 ms su FACTORY e 18 ms su PA.

**P5 – Il servizio restituisce il piano più economico di un portafoglio** (deciso il 7 dicembre
2026). Con i pesi che il backend usa per ECONOMIC, BALANCED e FAST (`VARIANT_WEIGHTS` in
`dispatcher/portfolio.py`, copiati da `PlanAssembler.objectiveWeights` con i cursori a 5; un test
controlla la formula), i tre piani della policy non sono tutti uguali nel 92% delle istanze di test,
ma il piano di una variante è il migliore dei tre secondo i propri pesi solo nel 45% dei casi (E9).
Per ogni richiesta il servizio (`dispatcher.portfolio.choose`) costruisce quindi:

- il piano della policy con i pesi della richiesta;
- i piani della policy con i pesi delle tre varianti diversi da quelli della richiesta, finché non
  è passata metà di `time_limit_ms`;
- i piani di EDD e di ATC con k = 0,5 / 1 / 2 / 4;

e restituisce il più economico secondo i pesi della richiesta; a parità vince la policy. Nessun
piano è così peggiore della migliore regola. Su val il portafoglio porta il guadagno rispetto alla
migliore regola da −11,9% a −19,9%, a 78 ms per piano invece di 14 (E10). Il backend non cambia:
fa sempre tre chiamate con i pesi delle varianti e due con `solver` ATC ed EDD per le baseline.

**P6 – `confidence` nullo, niente `LOW_CONFIDENCE` per la policy** (7 dicembre 2026). La confidenza
softmax dei punteggi del ranker non predice la qualità del piano: su val va da 0,24 a 0,66, 62 piani
su 64 starebbero sotto la soglia 0,6 del contratto, e i piani a confidenza bassa vincono sulla
migliore regola più spesso di quelli a confidenza alta (69% contro 56%). Il servizio risponde
`confidence = null` e non applica `options.min_confidence`. Il controllo che la soglia doveva fare
lo fa il portafoglio: se una regola costa meno, si restituisce il piano della regola.

*Riconsiderato il 9 dicembre 2026:* CP-SAT resta solo offline, anche come riserva. "Quando il piano non è ottimo"
non si può sapere senza risolvere ogni richiesta con CP-SAT, cioè usarlo come motore in esercizio. "Quando non c'è
un piano ammissibile" con il Dispatcher succede solo se `max_lag_min` risulta violato (R5) o se `check_plan` trova un
errore (R6). Una riserva CP-SAT limitata a quest'ultimo caso, dopo policy e regole, resta un'idea da proporre al
professore dopo M1; senza il suo accordo non si fa.

**P7 – Pubblicazione e caricamento della policy** (7 dicembre 2026). `python -m m2.ranker publish`
crea `dati/modelli/pubblicati/m2-lgbm-<versione>/` con:

- `model.txt`;
- `meta.json`, con versione e `loader = "m2.serving:load_policy"`;
- `model_version.json`, il record del contratto C con le metriche della valutazione indicata
  (di solito test);
- `model_version.sql`, l'INSERT per la tabella `model_version` del backend.

Una versione pubblicata non si sovrascrive; `ACTIVE` è ammesso solo se la valutazione non è peggiore
di ATC ed EDD (contratto C). Il servizio legge `FLOWSYNC_POLICY_MODEL` all'avvio, importa la
funzione scritta in `loader` e ne riceve un oggetto con `version` e `make_rule()`. Così
`dispatcher` non importa `m2` (K1) e la GNN porterà il suo caricatore. Se il caricamento fallisce,
il servizio parte lo stesso con le sole regole e `/health` non riporta la policy. Una `Rule` nuova
per richiesta (la `Rule` ha uno stato); la previsione di LightGBM è protetta da un lock perché
FastAPI risponde da più thread.

**P8 – Esito della risposta con la policy caricata** (7 dicembre 2026):

| Caso | `status` | `solver` | `model_versions` | warning |
|---|---|---|---|---|
| vince un piano della policy | `OK` | `POLICY` | `{"policy": <versione>}` | solo se viene dai pesi di un'altra variante |
| vince una regola | `OK` | `ATC` o `EDD` | `{}` | "La regola … costa meno della policy …" |
| la policy va in errore | `FALLBACK`, `fallback_reason = ERROR` | `ATC` o `EDD` | `{}` | "Policy M2 in errore …" |
| nessuna policy caricata | `FALLBACK`, `fallback_reason = ERROR` | `ATC` o `EDD` | `{}` | "Policy M2 non disponibile …" |

Quando vince una regola la risposta è `OK` e non `FALLBACK`: il servizio ha funzionato come
previsto e il piano è il migliore trovato. Con `allow_fallback = false` gli ultimi due casi
rispondono 503.

**P9 – Piano economico = meno euro, piano rapido = finisce prima** (16 dicembre 2026, deciso da Alessio;
modifica fatta da Alessio anche nella parte di Leonardo, da rivedere con lui). Nella demo il piano ECONOMIC era il
più caro dei tre (4.328 € contro 4.304 e 4.260): i suoi pesi premiavano i pochi setup e il costo in euro non era
nell'obiettivo.

- Contratto B.1 v1.3: `resources[].cost_per_hour` (euro/ora, facoltativo) e la voce `cost` negli
  `objective_weights`. Il backend manda ECONOMIC = `{"cost": 1}`, FAST = `{"makespan": 1}`, BALANCED come prima.
- `Kpis.total_cost` (default 0): minuti di lavorazione * `cost_per_hour` / 60 su ogni risorsa del modo, setup
  esclusi; coincide con il costo stimato del backend (`PlanKpis`), verificato sulla richiesta della demo
  (4.163,17 € nel servizio, 4.163 € nel backend). Scala della voce `cost` in `objective.scales`: `min_cost`, il
  piano con ogni attività sul suo modo meno caro (1 se nessuna risorsa ha un costo).
- `rules.make_cheapest(order, k, tolerance_min)`: ogni attività sul modo meno caro tra quelli che finiscono al
  massimo `tolerance_min` minuti dopo il più rapido; ordine EDD o ATC. Il costo non dipende dall'ordine, ma il
  minimo assoluto (`tolerance_min = None`) nella demo esce dall'orizzonte: la CNC 2 da sola non regge il carico
  della settimana (INFEASIBLE con tolleranza illimitata e con 960 min). Il portafoglio prova le tolleranze
  `CHEAPEST_TOLERANCES_MIN` (∞, 960, 480, 240, 120, 60) con EDD e ATC k=1, 2, **solo se i pesi hanno la voce
  `cost`**: per le altre richieste i piani candidati non cambiano. 18 piani in più, ~0,1 s.
- Portafoglio: a parità di costo composto vince il ritardo pesato più basso (ECONOMIC e FAST hanno una sola voce e
  pareggiano spesso), poi il primo provato. Niente piccolo peso sul ritardo: con le scale normalizzate anche 0,01
  supererebbe la differenza di costo tra i piani (2–4%).
- `VARIANT_WEIGHTS` = i pesi nuovi (servono a `m2/evaluate.py`); i piani in più della policy usano
  `POLICY_WEIGHTS`, che tiene **anche i pesi di prima** (ECONOMIC_V1, FAST_V1). Togliendoli il BALANCED della demo
  passava da 2 a 3 commesse in ritardo (13,8 h invece di 14,6 h ma con una commessa in più), perché il suo piano
  migliore veniva dalla policy costruita con i vecchi pesi dell'ECONOMIC. Con entrambi, BALANCED e FAST della demo
  sono identici a prima.
- La policy M2 non conosce il costo: `features.py` legge solo i pesi di makespan, ritardo e setup (con `{"cost": 1}`
  li vede a 0). Il piano ECONOMIC viene quasi sempre da `make_cheapest` (nella demo: EDD con tolleranza 480 min,
  4.163 € contro 4.260 del FAST, 6 commesse in ritardo). Rendere la policy consapevole del costo (feature e nuovo
  addestramento) e far ottimizzare il costo al teacher CP-SAT sono passi successivi.
