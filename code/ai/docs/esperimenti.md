# Registro degli esperimenti – parte AI

Una voce per ogni prova, con data, cosa si è misurato e cosa se ne è concluso.
I comandi per ripetere le misure sono nel [README](../README.md).

---

## E1 – Conversione dei benchmark job shop e flexible job shop

**Data:** 11 novembre 2026

**Cosa:** conversione di tutte le istanze FJSP e JSP disponibili nello schema
comune, con validazione di ciascuna.

| Dataset | Istanze | Errori | Con valore noto |
|---|---|---|---|
| Brandimarte | 10 | 0 | 0 |
| Hurink (edata, rdata, sdata, vdata) | 264 | 0 | 0 |
| Barnes | 21 | 0 | 0 |
| Dauzère-Pérès e Paulli | 18 | 0 | 0 |
| Fattahi | 20 | 0 | 0 |
| Kacem | 4 | 0 | 0 |
| JSPLIB | 162 | 0 | 152 (103 ottimi, 49 solo bound) |
| Demirkol | 80 | 0 | 0 |
| Taillard e Adams (TU/e) | 85 | 0 | 75 |

**Conclusioni:** i convertitori leggono tutti i file. Per JSPLIB il numero di
job, macchine e attività coincide con i metadati ufficiali di ogni istanza.
Mancano i valori noti di ta71–ta80 (nulli anche in `instances.json`), di
Demirkol e di tutto l'FJSP. Un file `.DS_Store` nella cartella Taillard
generava un errore: i file nascosti ora vengono ignorati.

---

## E2 – Prime istanze generate

**Data:** 11 novembre 2026

**Cosa:** 200 istanze per profilo con le scadenze della prima versione.

| Profilo | Attività (min / media / max) | Istanze con setup | Dimensione file (media / max) |
|---|---|---|---|
| FACTORY | 20 / 45 / 77 | 110 su 200 | 91 KB / 456 KB |
| PA | 20 / 67 / 123 | 0 | 51 KB / 124 KB |

Pesi medi degli obiettivi: FACTORY makespan 0,41, ritardo 0,41, setup 0,19;
PA makespan 0,23, ritardo 0,77.

**Conclusioni:** tutte le istanze sono valide. I setup elencati coppia per
coppia arrivano a 3208 voci per istanza: è la causa dei file grandi (vedi
decisione D5).

---

## E3 – Taratura su Brandimarte

**Data:** 11 novembre 2026

**Cosa:** taratura del profilo FACTORY sulle 10 istanze Brandimarte.

| Parametro | FACTORY predefinito | Tarato su Brandimarte |
|---|---|---|
| Job | 5–15 | 10–20 |
| Macchine | 4–10 | 4–15 |
| Attività per job | 3–6 | 5–15 |
| Alternative per attività | 1–3 | 1–5 |
| Durate | 10–120 | 2–18 |

**Conclusioni:** la taratura funziona. Il profilo tarato non è stato adottato
come predefinito: le istanze Brandimarte sono più grandi di quanto conviene per
CP-SAT in fase di training.

---

## E4 – Baseline EDD e ATC e correzione delle scadenze

**Data:** 17 novembre 2026

### Benchmark

Tutte le 579 istanze convertite ricevono un piano ammissibile con entrambe le
regole. Gap medio del makespan rispetto al miglior valore noto, su JSPLIB:

| Regola | Gap medio |
|---|---|
| EDD | 36,3% |
| ATC (k = 2) | 48,7% |

Nessun makespan scende sotto il limite inferiore noto (controllato su tutte le
istanze JSPLIB con al massimo 300 attività). I benchmark non hanno scadenze: EDD
diventa "prima chi finisce prima" e ATC diventa peso ÷ durata, quindi nessuna
delle due è pensata per il makespan. Tempo medio per istanza: da 1 a 105 ms.

### Istanze generate, prima versione delle scadenze

Ritardo pesato medio su 200 istanze per profilo:

| Profilo | EDD | ATC k = 1 | ATC k = 2 |
|---|---|---|---|
| FACTORY | 216 | 220 | 252 |
| PA | 904 | 707 | 785 |

Con EDD il ritardo è zero in 122 istanze FACTORY su 200 e in 157 PA su 200.
EDD e ATC danno lo stesso ritardo in circa metà delle istanze FACTORY e in tre
quarti delle PA.

**Problema:** troppe istanze senza ritardo non insegnano nulla al modello sul
ritardo. Causa: la scadenza dipendeva solo dalla durata del job, ignorando la
coda sulle risorse condivise.

### Scelta dei nuovi intervalli

> Le colonne ATC di questa tabella e della successiva sono state misurate con
> la versione di ATC poi corretta il 17 novembre (voce E5). Le colonne EDD e la
> scelta degli intervalli restano valide.

Nuova formula delle scadenze (decisione G4). Prova di cinque intervalli di
`due_slack` su 150 istanze per profilo, misurando con EDD:

| Profilo | `due_slack` | Istanze con ritardo zero | Job in ritardo | Ritardo pes. EDD | ATC k = 1 | ATC k = 2 |
|---|---|---|---|---|---|---|
| FACTORY | 0–1,0 | 44 | 19% | 336 | 313 | 311 |
| FACTORY | **0–0,6** | **18** | **37%** | 938 | 948 | 910 |
| FACTORY | 0–0,4 | 8 | 47% | 1434 | 1409 | 1368 |
| FACTORY | 0,1–0,5 | 18 | 34% | 992 | 934 | 943 |
| FACTORY | 0–0,3 | 5 | 52% | 1706 | 1706 | 1646 |
| PA | 0–1,0 | 82 | 13% | 1483 | 1142 | 1115 |
| PA | 0–0,6 | 43 | 23% | 3073 | 2346 | 2422 |
| PA | **0–0,4** | **27** | **33%** | 4466 | 3320 | 3444 |
| PA | 0,1–0,5 | 38 | 24% | 3173 | 2209 | 2450 |
| PA | 0–0,3 | 22 | 37% | 5069 | 4062 | 4145 |

Scelti FACTORY 0–0,6 e PA 0–0,4: poche istanze senza ritardo, circa un terzo
dei job in ritardo. Intervalli più stretti mettono in ritardo metà dei job, e
le istanze diventano tutte difficili allo stesso modo.

### Istanze generate, nuova versione

Ritardo pesato medio su 200 istanze per profilo (le istanze in `data/generated`):

| Profilo | EDD | ATC k = 1 | ATC k = 2 |
|---|---|---|---|
| FACTORY | 925 | 954 | 903 |
| PA | 4115 | 3141 | 3259 |

**Conclusioni:**

- ATC batte EDD in entrambi i profili, nettamente su PA, come ci si aspetta da
  una regola che usa i pesi dei clienti.
- Il miglior `k` dipende dal profilo (2 per FACTORY, 1 per PA); il default
  resta 2. Da rivedere quando i profili saranno tarati su dati reali.
- Le percentuali di ritardo sono plausibili ma non verificate su dati reali.

---

## E5 – Correzione della scelta del modo in ATC

**Data:** 17 novembre 2026

**Problema:** preparando l'esempio per il report, ATC ha assegnato l'ultima
attività di un job alla macchina M2 (fine a 166, job in ritardo) invece che a
M1 (fine a 109, job in orario). L'indice ATC veniva calcolato per ogni modo
usando la sua fine: il modo che finiva più tardi aveva margine nullo, quindi
indice di urgenza massimo, e vinceva.

**Correzione:** ATC ora sceglie l'attività e, per quella, il modo che finisce
prima; l'indice di ogni attività è calcolato su quel modo (decisione R7).
Aggiunto un test con il caso trovato. EDD non cambia; sui benchmark job shop
(un solo modo per attività) i risultati non cambiano: JSPLIB resta al 48,7%.

**Nuove misure** – ritardo pesato medio, 150 istanze per profilo:

| Profilo | `due_slack` | EDD | ATC k = 1 | ATC k = 2 |
|---|---|---|---|---|
| FACTORY | 0–1,0 | 336 | 202 | 221 |
| FACTORY | **0–0,6** | 938 | 729 | 738 |
| FACTORY | 0–0,4 | 1434 | 1150 | 1198 |
| FACTORY | 0,1–0,5 | 992 | 742 | 811 |
| FACTORY | 0–0,3 | 1706 | 1440 | 1434 |
| PA | 0–1,0 | 1483 | 964 | 938 |
| PA | 0–0,6 | 3073 | 1845 | 2033 |
| PA | **0–0,4** | 4466 | 2621 | 2947 |
| PA | 0,1–0,5 | 3173 | 1750 | 2065 |
| PA | 0–0,3 | 5069 | 3150 | 3486 |

Sulle 200 istanze per profilo in `data/generated`:

| Profilo | EDD | ATC k = 1 | ATC k = 2 |
|---|---|---|---|
| FACTORY | 925 | 739 | 747 |
| PA | 4115 | 2465 | 2758 |

**Conclusioni:**

- ATC batte EDD nettamente in entrambi i profili: −19% di ritardo pesato su
  FACTORY, −33% su PA (con k = 2).
- Con la correzione, k = 1 è migliore o uguale a k = 2 in quasi tutti i casi.
  Il default resta 2 in attesa di una decisione; da rivedere prima del pilota.

---

## E6 – Teacher CP-SAT (23 novembre 2026)

**Cosa:** il teacher (`p06_ai.teacher`, OR-Tools 9.15) eseguito sulle 400
istanze generate (200 FACTORY, 200 PA), 10 s per istanza, 8 thread, hint dal
miglior piano tra EDD, ATC k = 1 e ATC k = 2. Costo = obiettivo composto
(decisione T1).

**Controllo sui benchmark:** su 22 istanze JSPLIB con ottimo noto (ft06,
ft10, ft20, la01–la19), 5 s per istanza: tutte risolte all'ottimo dimostrato
e makespan uguale all'ottimo della letteratura (ft06 = 55, ft10 = 930, ...).

**Risultati sulle istanze generate:**

| Profilo | Ottime dimostrate | Senza piano | Gap mediano | Gap medio | Costo vs migliore regola | Secondi medi |
|---|---|---|---|---|---|---|
| FACTORY | 95 / 200 | 0 | 4,5% | 22,1% | −27,9% | 5,9 |
| PA | 141 / 200 | 0 | 0,0% | 13,8% | −32,8% | 3,9 |

**Conclusioni:**

- Il teacher è nettamente migliore delle regole: c'è margine perché la policy
  M2, imitandolo, batta ATC.
- Su FACTORY metà delle istanze arriva al limite di tempo: sono quelle con
  setup dipendenti dalla sequenza (vincolo Circuit). Il gap medio alto viene
  da un lower bound debole, non necessariamente da soluzioni cattive (T6).
- Con 8 thread i risultati non sono ripetibili esattamente (T5): FACTORY
  seed-0 ha dato costo 0,450 in una prova e 0,482 nell'esecuzione completa.
  Per questo il dataset si costruisce dalle soluzioni salvate.

**Da provare:** 30 s per istanza solo su quelle FACTORY non ottime, per vedere
quanto migliora la qualità delle etichette.

## E7 – Dataset v1 per la policy M2 (23 novembre 2026)

**Cosa:** `p06_ai.dataset` sulle soluzioni di E6, nessun filtro sul gap, split
70/15/15 per istanza con seme 0. Output in `data/datasets/v1/`.

| Split | Istanze | Passi (gruppi) | Righe (candidati) |
|---|---|---|---|
| train | 287 | 16.198 | 178.550 |
| val | 64 | 3.472 | 35.458 |
| test | 49 | 2.705 | 24.170 |

Candidati per passo in media: 7,4 su FACTORY e 12,8 su PA. Passi con un solo
candidato (nessuna scelta): 4,5% su FACTORY e 2,7% su PA.

**Fedeltà delle etichette:** il piano ottenuto rigiocando le scelte del teacher
nel Dispatcher (il massimo per un imitatore perfetto) costa in media:

| Profilo | Rigiocato vs teacher | Rigiocato vs migliore regola | Istanze dove il rigiocato è peggio delle regole |
|---|---|---|---|
| FACTORY | +3,2% | −26,0% | 6 / 200 |
| PA | +5,0% | −30,3% | 8 / 200 |

La perdita viene dal Dispatcher, che accoda le attività sulle risorse e
considera solo l'insieme attivo: alcune sequenze del teacher non sono
riproducibili esattamente. In 17 istanze FACTORY il rigiocato è anzi migliore
del teacher (soluzioni non ottime che il Dispatcher compatta).

**Conclusioni:**

- Un imitatore perfetto starebbe circa il 26–30% sotto la migliore regola: è
  il tetto per la policy M2 con questo Dispatcher.
- Il dataset è pronto per il task "Policy training": ranker con un gruppo per
  passo, etichetta 1 sul candidato del teacher.

## E8 – Banco di valutazione: regole e margine per la policy (7 dicembre 2026)

**Cosa:** `python -m m2.evaluate --policy EDD ATC RANDOM --accuracy` su val (64 istanze) e test
(49) del dataset v1. Costo composto del piano di ogni istanza contro EDD, ATC (k = 0,5, 1, 2, 4),
la migliore tra queste regole, il teacher e il piano del teacher rigiocato nel Dispatcher.
Risultati in `dati/valutazioni/regole_{val,test}.{csv,json}`. Differenze come media geometrica
dei rapporti per istanza (decisione V3).

**Controlli del banco:** ATC valutato come policy ridà esattamente i costi di `solve_atc` (test),
e la migliore regola coincide con il piano del metodo di riserva del servizio (test). Nessun piano
non ammissibile.

**Costo medio dei riferimenti:**

| Split | Profilo | Istanze | EDD | ATC k = 2 | Migliore regola | Teacher | Rigiocato |
|---|---|---|---|---|---|---|---|
| val | FACTORY | 32 | 1,076 | 1,000 | 0,906 | 0,715 | 0,726 |
| val | PA | 32 | 1,138 | 0,791 | 0,640 | 0,418 | 0,421 |
| test | FACTORY | 23 | 0,949 | 0,901 | 0,764 | 0,586 | 0,603 |
| test | PA | 26 | 1,917 | 1,456 | 1,254 | 0,702 | 0,709 |

**Margine** (media geometrica per istanza):

| Split | Profilo | ATC k = 2 vs migliore regola | Migliore regola vs teacher | Rigiocato vs migliore regola |
|---|---|---|---|---|
| val | FACTORY | +13,3% | +32,3% | −23,2% |
| val | PA | +29,0% | +60,2% | −37,0% |
| val | tutte | +20,9% | +45,6% | −30,4% |
| test | FACTORY | +20,6% | +49,4% | −30,6% |
| test | PA | +23,0% | +74,5% | −41,5% |
| test | tutte | +21,9% | +62,2% | −36,6% |

Il rigiocato è peggiore della migliore regola in 1 istanza su 64 di val e 4 su 49 di test.
Nessuna regola domina: su val la migliore è ATC k = 0,5 in 23 istanze, k = 1 e k = 2 in 12, EDD
in 9, k = 4 in 8.

**Policy casuale** (riferimento basso): +123% rispetto alla migliore regola su val, +130% su test;
accuratezza top-1 16,4% su val e 19,6% su test (14,1% e 15,9% senza i passi con un solo
candidato).

**Media aritmetica scartata:** su val, la media aritmetica delle differenze di ATC k = 2 rispetto
al teacher è +135%, la mediana +36%, la media geometrica +76%. Le tre istanze più lontane sono PA
con teacher sotto 0,13 (seed-114: teacher 0,036, ATC 0,696). Da qui la decisione V3.

**Conclusioni:**

- La soglia di M1 è la migliore regola, un portafoglio di cinque regole: ATC k = 2 da solo costa
  circa il 21% in più. Battere ATC k = 2 non basta.
- Un imitatore perfetto starebbe circa il 30–37% sotto la migliore regola (rigiocato): il margine
  c'è, più ampio su PA.
- Val e test differiscono parecchio su PA (migliore regola vs teacher +60% contro +75%): con 26–32
  istanze per profilo le medie sono rumorose. Per il verdetto di M1 conviene guardare anche le quote
  di vittorie, non solo la media.

## E9 – Pilota LightGBM e verdetto di M1 (7 dicembre 2026)

**Cosa:** ranker LightGBM `lambdarank` sul dataset v1 (decisioni P1–P4), scelto su val e valutato
una sola volta su test col criterio di M1 (V5). Comandi:

```bash
python -m m2.ranker sweep --out ../../dati/modelli/m2-lgbm/sweep
python -m m2.evaluate --split test --policy EDD ATC --model ../../dati/modelli/m2-lgbm/sweep/lr0.05-nl31-md20 \
    --accuracy --variants --csv ../../dati/valutazioni/m1_test.csv --json ../../dati/valutazioni/m1_test.json
```

**Training:** circa 5 secondi per configurazione. Accuratezza top-1 su val 51,5–52,4% in tutte le
18 configurazioni (policy casuale: 16,4%). Feature più importanti del modello scelto (guadagno):
`start_delay` 32%, `fastest_mode` 14%, `slack` 7%, `progress` 6%, `work_after` 5%, `end_rank` 5%,
`n_candidates` 5%, `atc_rel` 5%.

**Scelta su val:** le 18 configurazioni danno da −7,2% a −11,9% rispetto alla migliore regola
(media geometrica) e vincono nel 55–67% delle istanze. Scelta `lr0.05-nl31-md20`.

**Risultati** (media geometrica dei rapporti per istanza; tra parentesi la mediana):

| Split | Profilo | Istanze | vs migliore regola | Vince sulla migliore regola | vs ATC k = 2 | vs teacher | vs rigiocato | ms per piano |
|---|---|---|---|---|---|---|---|---|
| val | FACTORY | 32 | −0,8% (−4,0%) | 59% | −12,4% | +31,2% | +29,2% | 9 |
| val | PA | 32 | −21,7% (−6,0%) | 66% | −39,3% | +25,4% | +24,2% | 23 |
| val | tutte | 64 | −11,9% (−4,7%) | 62% | −27,1% | +28,3% | +26,6% | 16 |
| test | FACTORY | 23 | −1,8% (−4,3%) | 70% | −18,5% | +46,7% | +41,6% | 9 |
| test | PA | 26 | −19,2% (−14,8%) | 81% | −34,3% | +41,0% | +38,1% | 18 |
| test | tutte | 49 | **−11,4%** (−8,2%) | **76%** | −27,3% | +43,7% | +39,7% | 14 |

Su test vince anche su ATC k = 2 nell'88% delle istanze e su EDD nel 94%. Accuratezza top-1 su
test 50,2% (47,9% senza i passi con un solo candidato).

**Verdetto di M1 (criterio V5, su test):** (a) piani non ammissibili: 0; (b) media geometrica
rispetto alla migliore regola: −11,4% < 0; (c) vince nel 75,5% delle istanze > 50%. **Il pilota
passa M1.**

**Tre varianti con i pesi del backend** (test; decisione P5):

| Profilo | Piani non tutti uguali | Tre piani diversi | Piano migliore per i suoi pesi | vs migl. regola ECONOMIC | BALANCED | FAST |
|---|---|---|---|---|---|---|
| FACTORY | 96% | 57% | 46% | −6,3% | −5,9% | −9,0% |
| PA | 88% | 73% | 44% | −12,9% | −13,9% | −9,7% |
| tutte | 92% | 65% | 45% | −9,9% | −10,2% | −9,4% |

EDD e ATC danno tre piani identici (non usano i pesi). Su val i numeri sono simili (91% non
uguali, 44% migliore per i suoi pesi).

**Conclusioni:**

- La policy appresa batte il metodo di riserva di oggi: −11% di costo e più economica in tre
  istanze su quattro. Il guadagno è quasi tutto su PA; su FACTORY è piccolo in media (−2%) anche se
  vince nel 70% delle istanze.
- Resta molto margine: il rigiocato del teacher è ancora circa il 40% sotto la policy. È lo spazio
  per la GNN e per DAgger.
- I pesi entrano nelle scelte, ma non abbastanza da garantire che FAST sia il piano più rapido:
  serve la scelta nel servizio proposta in P5.
- Val e test concordano sul segno e sull'ordine di grandezza.

## E10 – Portafoglio del servizio e prova col backend (7 dicembre 2026)

**Cosa:** il piano che il servizio restituisce con la policy caricata (decisione P5): il più
economico tra la policy (pesi della richiesta e delle tre varianti) e EDD e ATC. Misurato su val,
perché test resta per i verdetti (V4). Modello `lr0.05-nl31-md20`, pubblicato come
`m2-lgbm-1.0.0`. Comando:

```bash
python -m m2.evaluate --split val --policy --model ../../dati/modelli/m2-lgbm/sweep/lr0.05-nl31-md20 \
    --portfolio --csv ../../dati/valutazioni/portafoglio_val.csv --json ../../dati/valutazioni/portafoglio_val.json
```

**Risultati** (val, 64 istanze, pesi delle istanze; media geometrica dei rapporti per istanza):

| Piano | Profilo | vs migliore regola | Vince / pari sulla migliore regola | vs ATC k = 2 | vs teacher | ms per piano |
|---|---|---|---|---|---|---|
| policy | FACTORY | −0,8% | 59% / 0% | −12,4% | +31,2% | 8 |
| policy | PA | −21,7% | 66% / 0% | −39,3% | +25,4% | 20 |
| policy | tutte | −11,9% | 62% / 0% | −27,1% | +28,3% | 14 |
| portafoglio | FACTORY | −12,9% | 75% / 25% | −23,1% | +15,2% | 43 |
| portafoglio | PA | −26,3% | 84% / 16% | −42,9% | +18,0% | 113 |
| portafoglio | tutte | **−19,9%** | 80% / 20% | −33,7% | +16,6% | 78 |

Da dove viene il piano scelto: policy coi pesi della richiesta 21 volte su 64, policy coi pesi di
ECONOMIC 15, di FAST 8, di BALANCED 8, ATC 10, EDD 2. Nei pareggi (20%) vince la policy perché
viene prima, ma il piano è quello di una regola.

Con i pesi delle tre varianti del backend al posto di quelli delle istanze:

| Variante | policy sola vs migliore regola | portafoglio vs migliore regola |
|---|---|---|
| ECONOMIC | −9,1% | −15,2% |
| BALANCED | −6,2% | −15,1% |
| FAST | −5,8% | −9,4% |

**Prova col backend:** servizio con `FLOWSYNC_POLICY_MODEL` sul modello pubblicato, backend con
`mvn spring-boot:run -Pdev`, richiesta del pianificatore per C-101, C-102 e C-103 (cursori a 5). La
richiesta arriva a `COMPLETED`; i tre piani hanno `solver = POLICY`, `modelVersion = m2-lgbm-1.0.0`,
`confidence` nullo e stato `PROPOSED`; le baseline ATC ed EDD arrivano con `solver` esplicito. Sui
dati del seed (tre commesse con scadenze larghe) i tre piani e le due baseline hanno gli stessi
KPI: l'istanza è troppo piccola per distinguerli.

**Conclusioni:**

- Il portafoglio è la policy di esercizio: non perde mai con le regole e guadagna altri 8 punti
  rispetto alla policy da sola, soprattutto su FACTORY (da −0,8% a −12,9%).
- Più di metà dei piani scelti viene dalla policy con pesi diversi da quelli della richiesta: la
  policy da sola usa male i pesi, ed è un punto da migliorare con la GNN.
- Il costo in tempo (78 ms, 113 su PA) è lontano dai 5 secondi di `time_limit_ms`.

## E11 – Prima versione di M1 (8 dicembre 2026)

**Cosa:** `m1.logs` sugli 8 log di 4TU, poi `m1.train` per famiglia (versione v1, copertura
voluta 80%, iperparametri di default). Il test (Road Traffic Fines) non è stato toccato.

| Famiglia | Osservazioni train / calib / val | Durata mediana | Tipo |
|---|---|---|---|
| FACTORY | 3.210 / 517 / 816 | 101 min | lavorazione |
| SERVICES | 17.633 / 3.146 / 20.903 | 10 min | lavorazione |
| PA | 172.620 / 26.432 / 57.927 | 0 (52% nello stesso giorno), 90° percentile 1 giorno | attraversamento |

**Risultati sulla validazione** (MAE della mediana e ampiezza mediana dell'intervallo in minuti;
copertura dell'intervallo calibrato):

| Famiglia | Modello | MAE | Pinball | Copertura | Ampiezza |
|---|---|---|---|---|---|
| FACTORY | M1 | **93,4** | **29,7** | 0,86 | **315** |
| FACTORY | storico per attività | 99,9 | 31,6 | 0,84 | 394 |
| FACTORY | storico globale | 122,1 | 39,5 | 0,85 | 497 |
| SERVICES | M1 | 10,6 | 3,73 | 0,65 | 22 |
| SERVICES | storico per attività | 10,4 | 3,55 | 0,69 | 19 |
| PA (senza risorsa) | M1 | 2.658 | 1.111 | 0,84 | 7 |
| PA | storico per attività | 2.667 | 1.144 | 0,90 | 2 |

Con la risorsa, M1 sulla PA ha MAE 2.569 ma copertura 0,67 sul comune nuovo (X7).

**Conclusioni:**

- FACTORY: M1 è meglio dello storico per attività (MAE −6,5%, intervallo più stretto del 20%
  con copertura simile) e molto meglio di quello globale (MAE −24%). Dopo il tipo di attività,
  le feature più usate sono risorsa, posizione nel caso e ripetizioni. Pochi dati (225 casi): il
guadagno va confermato.
- SERVICES: nessun guadagno sullo storico, e la copertura scende per un cambiamento del processo
  nel secondo semestre (X8). Ricalibrando sull'ultimo mese la copertura torna al 77%.
- PA: i tempi di attraversamento a granularità di giorno sono dominati dall'attesa; lo storico
  per attività fa quasi quanto M1. Utile soprattutto la stima dell'intervallo.
- Il passo successivo che conta di più non è il modello ma il collegamento al servizio e la
  ricalibrazione con i dati reali; poi feature di carico (attività aperte sulla risorsa) quando
  arriveranno dal backend.

## E12 – M1 v2: storia, carico e ricalibrazione mobile (8 dicembre 2026)

**Cosa:** stesse osservazioni di E11 con le feature di storia e carico (X9), stessi iperparametri. Per
tutte le famiglie due modelli: `base` (feature della v1) e `full` (anche storia e carico). Per
tutti, oltre al margine calcolato su `calib`, la ricalibrazione mobile su 30 giorni (X10).

**Risultati sulla validazione** (minuti; copertura voluta 80%):

| Famiglia | Modello | MAE | Pinball | Copertura (calib) | Copertura (mobile) | Ampiezza (mobile) |
|---|---|---|---|---|---|---|
| FACTORY | storico per attività | 99,9 | 31,6 | 0,84 | – | – |
| FACTORY | M1 base (= v1) | **93,4** | **29,7** | 0,86 | **0,85** | 302 |
| FACTORY | M1 full | 95,6 | 30,1 | 0,85 | 0,84 | 302 |
| SERVICES | storico per attività | 10,36 | 3,55 | 0,69 | – | – |
| SERVICES | M1 base (= v1) | 10,61 | 3,73 | 0,65 | 0,78 | 37 |
| SERVICES | M1 full | **9,60** | **3,40** | 0,68 | **0,78** | 28 |
| PA | storico per attività | 2.667 | 1.144 | 0,90 | – | – |
| PA | M1 base (= v1) | 2.658 | 1.111 | 0,84 | 0,84 | 7 |
| PA | M1 full | **2.527** | **1.067** | 0,86 | **0,86** | 2 |

**Conclusioni:**

- SERVICES: con storia e carico M1 batte lo storico per attività (MAE −7,3%, pinball −4,2%),
  mentre la v1 no. La ricalibrazione mobile porta la copertura da 0,68 a 0,78, con un intervallo
  più stretto di quello della v1 ricalibrata (28 contro 37 minuti). Le feature più usate dopo la
  risorsa sono le due mediane storiche.
- PA: MAE −5,3% e pinball −6,7% rispetto allo storico, copertura 0,86. Le mediane storiche
  (attività e risorsa nel comune, attività) diventano le feature più usate.
- FACTORY: la storia non aiuta con 225 casi; resta il modello della v1. La ricalibrazione mobile
  mantiene la copertura (0,85) con un intervallo un po' più stretto.
- Modelli v2 scelti (`dati/m1/models/<FAMIGLIA>/v2`): FACTORY base, SERVICES full, PA full senza
  risorsa. I modelli di confronto sono in `dati/m1/models_base/`.

## E13 – Benchmark di validazione con setup e assemblaggio (9 dicembre 2026)

**Cosa:** conversione di Fattahi SDST (`fjsp_sdst`), YFJS e DAFJS (`fajsp`) dal repository
TU/e (decisioni C5, C6), poi EDD e ATC (`dispatcher.baselines`) e il teacher CP-SAT con 10 s
per istanza (`m2.teacher`, output in `dati/teacher_bench/`) come riferimento: questi benchmark
non hanno valori noti nella repo. Obiettivo implicito: makespan.

| Dataset | Istanze | Attività | Macchine | Particolarità | CP-SAT ottimi | Gap mediano | Migliore regola vs CP-SAT (mediana) |
|---|---|---|---|---|---|---|---|
| Fattahi SDST | 20 | 4–48 | 2–8 | setup dipendenti dalla sequenza (12–1.646 coppie) | 17 / 20 | 0% | +29,6% |
| YFJS | 20 | 24–289 | 7–26 | 2–14 assemblaggi per istanza | 16 / 20 | 0% | +27,2% |
| DAFJS | 30 | 25–127 | 5–10 | 2–10 assemblaggi per istanza | 9 / 30 | 2,1% | +35,6% |

Tutti i 70 piani di CP-SAT passano la verifica di ammissibilità indipendente; EDD e ATC
producono un piano ammissibile su tutte le istanze.

**Conclusioni:**

- I nove benchmark di validazione del documento "Dataset per M1 e M2" sono ora tutti convertiti.
- Sui tre nuovi le regole stanno circa il 27–36% sopra CP-SAT: c'è margine per la policy M2, e
  sono i casi più vicini a FlowSync (setup, prodotti assemblati da più componenti).
- Per il pilota: confrontare M2 con EDD, ATC e con queste soluzioni di CP-SAT (gap della policy
dal riferimento), usando le stesse istanze di `dati/converted/`.
