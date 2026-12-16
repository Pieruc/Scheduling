# FlowSync: cronologia del progetto per la tesi

Questo file registra cosa è successo nel progetto e quando, e per ogni voce dice quali parti della
tesi toccare. Serve a tenere la tesi allineata al codice: la regola è "nessun fatto nella tesi senza
riscontro nel codice o nei documenti", quindi ogni voce rimanda alla sua fonte (commit, changelog,
esperimento, decisione).

Le fonti di dettaglio restano dove sono; qui c'è solo il riassunto:

| Area | Fonte di dettaglio |
|---|---|
| Backend | [`code/backend/CHANGELOG.md`](../../code/backend/CHANGELOG.md) |
| AI: misure | [`code/ai/docs/esperimenti.md`](../../code/ai/docs/esperimenti.md) (E1, E2, …) |
| AI: decisioni | [`code/ai/docs/decisioni.md`](../../code/ai/docs/decisioni.md) (K1, V1, P1, …) |
| Contratti tra le parti | [`CONTRATTI_API.md`](../../CONTRATTI_API.md) |
| Tutto | `git log` |

I riquadri `\status{...}` della tesi sono datati **7 dicembre 2026** (`\statusdate` in `tesi.tex`).

## Come si aggiorna

- Una voce per ogni cambiamento che la tesi deve raccontare, sotto la data in cui è avvenuto, con
  l'area (`frontend`, `backend`, `AI`, `thesis`, `docs`), il commit (o "non committato") e una riga
  *Tesi:* con i capitoli da toccare.
- Quando la tesi è aggiornata, la voce esce da [Da riportare nella tesi](#da-riportare-nella-tesi):
  si aggiorna anche `\statusdate` e il riquadro `\status{...}` del capitolo.
- I numeri (test, istanze, percentuali) si copiano dalla fonte, non si arrotondano a memoria.

## Da riportare nella tesi

Stato controllato il 7 dicembre 2026 sui sorgenti in `teoria/Tesi/chapters/`, dopo
l'aggiornamento della tesi dello stesso giorno.

- [ ] **Correzioni del backend del 27 novembre** (V11, fermi delle ripianificazioni, commesse già
  pianificate, interpretazione del periodo): `later/06_implementation` non cita ancora V11 e il
  riquadro di stato lo dice. `mvn test` passa dall'8 dicembre (93 test): si può riportare.
- [ ] **Frontend sul backend vero** (27 novembre): i riquadri lo dicono, ma la colonna FE della
  tabella dei requisiti (`later/03_requirements`) e il testo di `later/05b_functionalities` e
  `later/09_user_guide` descrivono ancora il frontend sul mock. È la parte di Mattia.
- [ ] **Backend del 10 dicembre** (non committato): ripianificazione provata da capo a fondo sullo scenario della
  demo; baseline senza piano non più restituite; circuit breaker e nuovi tentativi solo su 503 e timeout (B.4);
  FR-28 in parte (tipo di attività verso M1, intervallo della stima nel Gantt; manca la quantità). `mvn test`: 105
  test verdi. Capitoli: `later/06_implementation`, `later/03_requirements` (FR-28).
- [ ] **LLM locale per l'interpretazione** (10 dicembre, non committato, spento di default): l'LLM legge solo
  l'intenzione, il backend controlla e ricade sulle regole. Provato con Gemma 4 12B via LM Link (30–45 s). Capitoli:
  `later/06_implementation`, `05_architecture`.
- [ ] **Impianto caricato dall'LLM** (10 dicembre, non committato): database vuoto (profilo `vuoto`), mobilificio
  descritto a parole e letto da Gemma 4 12B con `scripts/impianto_llm.py`, poi pianificato con LLM, M1 e M2. Mostra che il
  modello è generico (cambia l'impianto, non il codice). Capitoli: `later/06_implementation`, `05_architecture`.
- [ ] **Richieste in italiano e in inglese** (16 dicembre, commit `6c0c5be`): regole e LLM leggono le due lingue,
  risposte in italiano. Capitolo: `later/06_implementation`.
- [ ] **Piano economico = meno euro, rapido = finisce prima** (16 dicembre, commit `f44116c`, `4a8b866`, `c342201`, contratto B v1.3,
  decisione P9): backend, servizio AI (voce `cost`, regola della macchina meno cara) e etichette del frontend.
  Capitoli: `later/05_architecture`, `later/06_implementation` (il costo in euro entra nell'obiettivo).
- [ ] **Decisione presa a M1** (18 dicembre, con la demo): in `03_gantt` c'è l'esito della valutazione, non la
  decisione presa con il relatore.

---

## Ottobre 2026: avvio e architettura

**26 ottobre.** Inizio del progetto: repo creata (`f3cfc0e`), primo Gantt (`0aec39c`), prima
architettura in Visual Paradigm (`a875957`).
*Tesi:* `01_introduction` (data d'inizio), `03_gantt`.

**27–30 ottobre.** Architettura software rivista (`6a94509`), Gantt alternativi e Gantt allineato
alle decisioni di architettura (`7fb9df3`, `255b3ed`), elenco dei dataset (`033dc17`, `9e4b9fd`),
struttura delle cartelle e informazioni per la presentazione (`79ec24c`).
*Tesi:* `05_architecture`, `03_gantt`, `02_background` (dataset).

## Novembre 2026

**2–5 novembre.** Presentazione per la milestone M0 del 6 novembre, con la parte sull'LLM, e prima
versione dei contratti API (`3a33a79`, `496bb48`, `b06a7c3`, `3d325c2`, `a568497`).
*Tesi:* `03_gantt` (M0 superata), `05_architecture` (contratti).

**11 novembre (AI).** Conversione dei benchmark JSP e FJSP, prime istanze generate, taratura su
Brandimarte (E1–E3).
*Tesi:* `later/05_ai_module`, `later/07_evaluation`.

**13–15 novembre.** Mockup del frontend e schema del database (`45dd9df`); Gantt v6 agile
(`37855e1`).
*Tesi:* `later/03_requirements`, `03_gantt`, `04_methodologies`.

**17 novembre.**
- AI: schema delle istanze, convertitori JSP/FJSP e generatore (`eea8e10`); baseline EDD e ATC con
  la correzione delle scadenze e della scelta del modo in ATC (E4, E5).
- Frontend: mockup v2, struttura React, tema, router, livello API con MSW, dashboard, risorse,
  commesse con editor del grafo (`64e811b` … `c732a46`).

*Tesi:* `later/05_ai_module`, `later/07_evaluation`, `later/06_implementation`, `later/05b_functionalities`.

**19 novembre.**
- AI: dispatcher, verifica di ammissibilità, baseline EDD/ATC e documentazione (`4432383`, `1ce9e93`).
- Backend: schema del database (V1–V6, seed V100) e applicazione Spring Boot con login JWT
  (`57e7f80`, `e70a358`); primo capitolo della tesi in repo.
- Frontend: nuova richiesta di pianificazione e confronto dei 3 piani, Gantt per risorsa
  (`62bcb9d`, `d89aca6`).

*Tesi:* `05_architecture`, `later/06_implementation` (migrazioni V1–V6), `later/05b_functionalities`.

**20 novembre.**
- Backend: registrazione con approvazione (V7), database in Docker (`38f9e3f`).
- Frontend: elenco dei piani, vista operatore, pagina dei modelli, audit, configurazione, commesse,
  login di prova, ripianificazione dopo un incidente (`83a6d1a` … `54f077d`).
- Sequence diagram in Visual Paradigm (`e993963`).

*Tesi:* `later/06_implementation`, `later/05b_functionalities`, `05_architecture` (sequence diagram).

**23 novembre (AI).** Teacher CP-SAT e dataset v1 per la policy M2 (E6, E7), committati il 25
(`fe1670d`).
*Tesi:* `later/05_ai_module`, `later/07_evaluation` (tabella del teacher: già presente).

**25 novembre.**
- Tesi: capitoli 4–5, bozze di modulo AI, implementazione e valutazione (`2bf18cc`); requisiti e
  funzionalità (`c64438a`); riscrittura come documento vivo con i riquadri `\status` (`def6995`);
  guida utente e guida per sviluppatori (`2a37d35`).
- Docs: README, contratti v1.1, struttura del frontend (`d6d368d`); niente più modalità shadow
  (`226dc4e`).
- Backend: commesse e grafo di processo (V8, seed V101–V102) (`d1d33b7`).
- Frontend: registrazione e gestione utenti (`3fc043b`).

*Tesi:* data dei riquadri `\status` (`\statusdate`).

**26 novembre (backend).** Contratto A completo: pianificazione con tre piani e due baseline,
ripianificazione, esecuzione, audit, modelli (V9, V10, seed V103–V104); 87 test, tutti verdi
(`d31eca6`). Nuovi sequence diagram e tesi.
*Tesi:* `later/06_implementation` (già con i 87 test), `later/03_requirements`, `03_gantt`.

**27 novembre.**
- Backend: container MySQL avviato e fermato da Spring col profilo `dev` (`539d4e8`); correzioni dopo
  le prove del frontend sul backend vero (V11, seed V105; nel changelog come "non ancora
  committato").
- Frontend: tutte e quattro le aree verificate sul backend vero (`1391463`, `347b8e3`, `f728029`,
  `3afca04`).

*Tesi:* `03_gantt` (integrazione verificata), `later/06_implementation` (V11: **da riportare**),
`later/10_developer_guide`.

## Dicembre 2026

**1 dicembre (AI).** Extra `train` (LightGBM, scikit-learn) e documentazione dei log di eventi per
M1 (`cfb9d73`).
*Tesi:* `later/05_ai_module` (modello di contesto M1).

**7 dicembre.**
- Repo riorganizzata in `teoria/`, `progetto/`, `code/` e `dati/`; codice AI diviso nei pacchetti
  `dispatcher`, `m1`, `m2` (`74b15c0`; decisione K1).
- AI, fase 1 (non committata): banco di valutazione della policy M2 (`m2/evaluate.py`), criterio di
  M1 fissato (decisioni V1–V5, E8).
- AI, fase 2 (non committata): pilota LightGBM `lambdarank` (`m2/ranker.py`). Su test: −11,4%
  rispetto alla migliore regola (mediana −8,2%), più economico nel 75,5% delle istanze, nessun piano
  non ammissibile: **passa il criterio di M1** (decisioni P1–P4, E9). Il verdetto va presentato alla
  milestone M1, allora prevista per l'11 dicembre (poi spostata al 18, vedi la voce del 9 dicembre).
- AI, fase 3 (non committata): il servizio carica la policy pubblicata (`m2-lgbm-1.0.0`) e
  restituisce il piano più economico tra policy e regole; su val −19,9% rispetto alla migliore
  regola, a 78 ms per piano. Provato da capo a fondo col backend: tre piani con
  `solver = POLICY` (decisioni P5–P8, E10). Contratti alla v1.2.

*Tesi:* `03_gantt` (esito di M1), `later/05_ai_module`, `later/07_evaluation`,
`later/06_implementation`, `05_architecture`, `later/10_developer_guide`: riportato nello stesso
giorno (voce seguente).

**7 dicembre (thesis, non committato).** Tesi aggiornata alla data del 7 dicembre:
- `\statusdate` portata al 7 dicembre e tutti i riquadri `\status{...}` riscritti;
- `03_gantt`: esito della valutazione di M1 col criterio fissato prima, aggiornamento
  dell'avanzamento al 7 dicembre;
- `later/05_ai_module`: pilota (LambdaMART con LightGBM), confidenza scartata, scelta del piano
  (portafoglio), pubblicazione e caricamento, GNN come passo successivo; pesi delle tre varianti;
  regole al posto della catena di fallback con CP-SAT;
- `later/07_evaluation`: protocollo per la policy, banco e margine (E8), pilota e verdetto di M1
  (E9), tre varianti, piano del servizio (E10);
- `later/06_implementation`: pacchetti AI, banco, training e pubblicazione, servizio con la
  policy, test AI (142), prova da capo a fondo col backend;
- `05_architecture`: contratti v1.2, pipeline e pubblicazione;
- `later/10_developer_guide`: comandi del pilota e del servizio con la policy, file nuovi, come
  pubblicare e come aggiungere un nuovo tipo di modello;
- `02_background`: learning to rank (LambdaMART, LightGBM) e tabella di posizionamento;
- `01_introduction`: ruoli del team come in `CLAUDE.md` (M2 ad Alessio Brutti);
- `later/03_requirements`: FR-29 e FR-30 nella colonna AI; FR-30 riscritto (niente CP-SAT online
  né soglia di confidenza);
- `00_abstract`, `04_methodologies`, `later/05b_functionalities`, `later/09_user_guide`: solo il
  testo dello stato;
- bibliografia: `burges2010lambdamart`, `ke2017lightgbm`.

**8 dicembre (backend, non committato).** Seed V106 per la demo del 18 dicembre: commesse C-105…C-110, scadenze
e fermo nella settimana dopo l'applicazione, policy `m2-lgbm-1.0.0` ACTIVE in `model_version`. Provato col servizio
AI: tre piani della policy, 2 commesse in ritardo (solo quelle a priorità bassa) contro 3 con ATC e 5 con EDD
(dettagli in `code/backend/CHANGELOG.md`). Provato anche nel frontend vero: percorso richiesta → tre piani →
confronto → Gantt funzionante; procedimento, prova generale e punti aperti in `progetto/note/scenario_demo.md`.
*Tesi:* `later/06_implementation` (V106), `03_gantt` (demo del 18 dicembre, dopo la demo).

**9 dicembre (backend, frontend, docs, non committato).** `/models/status` senza `cpSatAvailable` né
`confidenceThreshold` (contratto A.7 v1.2); la pagina *Modello AI* non mostra più CP-SAT come riserva né la soglia del
60%, ma come viene scelto il piano tra policy e regole (dettagli in `code/backend/CHANGELOG.md`). Slide per M1 in
`progetto/Presentazione/P06-18Dec-v1.pptx`.
*Tesi:* `later/05b_functionalities` (pagina del modello: "fallback chain", di Mattia), `03_gantt` (esito di M1,
dopo il 18 dicembre).

**9 dicembre (AI, non committato).** Dopo il merge con il lavoro di Leonardo: riferimenti agli esperimenti
rinumerati (`code/ai/README.md`: convertitori → E13; `m1/__init__.py`: M1 → E11 ed E12). Il `lower_bound` del
teacher ora sta sulla scala del costo (precisazione di T6): prima, per i pesi arrotondati a interi, poteva
superare il costo e `test_never_worse_than_dispatching_rules[PA]` falliva. Test AI: 154 passati, 9 saltati.
*Tesi:* nessun capitolo da toccare.

**9 dicembre (thesis, non committato).** Milestone M1 spostata dall'11 al 18 dicembre, insieme alla demo del
sistema; l'11 dicembre resta solo una consegna. Presentazione di M1 aggiornata e rinominata
`progetto/Presentazione/P06-18Dec-v1.pptx`.
*Tesi:* `03_gantt` (tabella delle milestone, riquadro di stato, elenco delle milestone): fatto.

**10 dicembre (backend, docs, non committato).** Prova via API del percorso della demo con approvazione e
ripianificazione dopo un guasto: funziona. Corretti tre difetti del backend (baseline senza piano restituite con KPI
nulli, interpretazione senza codici che sembrava ereditare le commesse, fermi su più giorni scritti male), con 5 test
nuovi. Nuovi `scripts/demo.sh` e `scripts/demo_e2e.py` nella radice, `progetto/note/copione_demo.md` e la lista per Mattia in fondo a
`scenario_demo.md` (dettagli in `code/backend/CHANGELOG.md`). Misurato: Bilanciato e Veloce coincidono perché su questo
scenario tutti i piani candidati finiscono al minuto 1440, quindi il peso del Veloce sulla fine dei lavori non sceglie
niente; succede anche con il cursore dei setup a 5 e a 7.
*Tesi:* `later/06_implementation` (ripianificazione provata), `03_gantt` (demo, dopo il 18 dicembre).

**10 dicembre (backend, non committato).** FR-28 in parte: la ProblemSpec porta `features.activity_type`, il backend
salva l'intervallo delle durate stimate da M1 (`context_adjustments`) e il Gantt lo restituisce; manca la quantità.
Circuit breaker di Resilience4j nel client del servizio AI e nuovo tentativo solo su 503 e timeout, come da
contratto B.4 (dettagli in `code/backend/CHANGELOG.md`).
*Tesi:* `later/06_implementation` (client del servizio AI, durate stimate), `later/03_requirements` (FR-28 parziale).

**10 dicembre (AI, non committato).** Tracciamento della policy M2 in esercizio: con `FLOWSYNC_M2_TRACE` ogni
decisione (candidati, 23 feature, punteggi, scelta) va in un file JSON Lines, e `python -m m2.trace_view` la mostra
dal vivo nel browser (decisione P9). Il piano non cambia; test AI: 161 passati, 9 saltati.
*Tesi:* `later/05_ai_module` (osservabilità della policy), eventualmente una figura del visore.

**10 dicembre (backend, non committato).** Interpretazione della richiesta con un LLM locale (per esempio Gemma 3
4B con LM Studio), spenta di default: l'LLM estrae commesse, periodo e preferenze scegliendo da un calendario e da un
elenco di commesse dati nel prompt, con risposta vincolata a uno schema JSON; il backend ricontrolla ogni campo e,
se l'LLM sbaglia o non risponde, usa le regole. Il contratto A.4 non cambia. Provato con Gemma 4 12B su un altro PC
via LM Link: 30–45 s a richiesta, perché il modello ragiona prima di rispondere. `mvn test`: 115 verdi.
*Tesi:* `later/06_implementation`, `05_architecture`.

**10 dicembre (backend e strumenti, non committato).** Database vuoto (profilo Spring `vuoto`, seed con soli utenti,
profili e modello M2) e `scripts/impianto_llm.py`: un impianto descritto a parole (un mobilificio inventato) lo legge Gemma 4
12B, una parte per volta e con schemi JSON, lo script lo controlla e lo carica via API. Poi la pianificazione da capo
a fondo: richiesta letta dall'LLM (anche «tranne la libreria dello Studio Ferri»), durate mancanti stimate da M1,
piani costruiti dalla policy M2, nessun ritardo.
*Tesi:* `later/06_implementation`, `05_architecture` (genericità del modello).

**15 dicembre (AI).** La policy M2 pubblicata (`dati/modelli/pubblicati/m2-lgbm-1.0.0`) entra in git come il modello
M1 (decisione P9): chi clona la repo avvia il servizio con la policy, non solo con le regole.
*Tesi:* `later/10_developer_guide` (dove sono i modelli per avviare il servizio).

**16 dicembre (backend, commit `6c0c5be`).** La richiesta di pianificazione si può scrivere in italiano o in inglese:
le regole riscrivono le espressioni di tempo inglesi in quelle italiane (`InterpretService.fromEnglish`), le parole
chiave dei pesi ci sono nelle due lingue, il prompt dell'LLM accetta le due lingue con un calendario bilingue. Le
risposte restano in italiano. Test: 121 (`CHANGELOG` del backend).
*Tesi:* `later/06_implementation`.

**16 dicembre (AI, backend, frontend e contratto B; commit `f44116c`, `4a8b866`, `c342201`).** Il piano «Economico» era il più caro dei tre nella demo: i
suoi pesi premiavano i pochi setup e il costo in euro era solo un KPI. Decisione: ECONOMIC = il piano che costa meno
in euro, FAST = quello che finisce prima, BALANCED invariato. Fatto lo stesso giorno da Alessio anche nelle parti
di Leonardo (servizio AI: `cost_per_hour`, `Kpis.total_cost`, voce `cost`, regola `make_cheapest`, decisione P9) e
di Mattia (etichette «Cheapest» / «Fastest»), con il loro avviso. Nella demo: Economical 4.163 € (prima 4.328 €),
Balanced e Fast invariati. Contratto B v1.3 in `CONTRATTI_API.md`.
*Tesi:* `later/05_architecture`, `later/06_implementation`.
