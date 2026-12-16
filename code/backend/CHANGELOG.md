# FlowSync backend: cosa è stato fatto, giorno per giorno

Registro delle modifiche al backend (`code/backend`) in ordine di tempo, con il commit di riferimento e, per ogni
voce, le parti della tesi da aggiornare. Serve a tenere allineati il codice e i capitoli
`later/03_requirements`, `03_gantt`, `05_architecture` e `later/06_implementation`.

Le voci senza commit sono modifiche presenti nella cartella di lavoro e non ancora committate.

---

## 19 novembre 2026: schema del database e prime API

**Commit `57e7f80` (18:57): schema e dominio**
- Migrazioni Flyway **V1–V6**: sicurezza (`app_user`), configurazione (risorse, competenze, calendari con turni e
  festività, fermi, setup), commesse (attività, modi, precedenze), pianificazione (richieste, piani, assegnazioni),
  decisioni ed esecuzione, audit e versioni dei modelli.
- Seed di sviluppo **V100**: l'officina dei mockup (utenti demo, 9 risorse, commesse C-101…C-104, manutenzione della
  CNC 2).
- Entità JPA dei moduli (monolite modulare: security, configuration, orders, planning, execution, audit, models).
- README con il diagramma ER.

**Commit `e70a358` (20:45): applicazione Spring Boot**
- Progetto Maven (Spring Boot 3.5, Java 21), `compose.yaml` con MySQL 8.4.
- Errori in formato RFC 7807 (`ApiException`, `ApiError`, `GlobalExceptionHandler`, trace id).
- Sicurezza: login JWT HS256 con access e refresh token (`/auth/login`, `/auth/refresh`, `/auth/me`), ruoli ADMIN,
  PLANNER, OPERATOR.
- Configurazione in lettura: risorse (anche creazione e modifica), competenze, calendari, con il riassunto dei turni.
- Swagger UI (springdoc).
- Primi test: `AuthApiTest`, `ResourceApiTest`, `SchemaAndMigrationsTest` (Testcontainers), `ShiftSummarizerTest`.

*Tesi:* architettura (moduli, sicurezza, formato degli errori), implementazione (fondamenta, autenticazione),
tabella delle migrazioni (V1–V6).

## 20 novembre 2026: registrazione e Docker

**Commit `38f9e3f` (10:15)**
- **V7**: registrazione con approvazione (`approved_at`, `approved_by`). `POST /auth/register` crea un account in
  attesa; l'amministratore approva con un ruolo, rifiuta, disattiva o riattiva (`/users`).
- Login di un account in attesa o disattivato: 403 `ACCOUNT_PENDING` / `ACCOUNT_DISABLED`, solo con password giusta.
- `.env` per password del database e segreto JWT (`.env.example` come modello), letto da Spring e da Docker Compose;
  avvio automatico del container con il profilo `dev`.
- Test: `RegistrationApiTest`.

*Tesi:* requisiti di registrazione, sequence diagram SD02, implementazione (registrazione), V7 nella tabella delle
migrazioni.

## 25 novembre 2026: commesse e grafo di processo

**Commit `d1d33b7` (15:25)**
- **V8**: `work_order.release_at`, competenze richieste come lista (`activity_skill`), modi delle attività con
  durata per risorsa (`activity_resource`), ritardo massimo nelle precedenze.
- API delle commesse (contratto A.3): elenco, creazione, modifica, annullamento; grafo di processo in lettura e
  scrittura con validazione (cicli, riferimenti, risorse) in `GraphValidator`.
- Profili di dominio (FACTORY, PA, PROJECT) e seed **V101** nel formato del contratto.
- Test: `OrderApiTest`, `GraphValidatorTest`.

**Commit `d6d368d` (16:09, Mattia Brizi)**
- Seed **V102**: utenti demo rinominati come nel frontend (`amministratore`, `pianificatore`, `operatore`), password
  `demo`. Test adattati ai nuovi nomi.

*Tesi:* modello dei dati (commesse, attività, modi), V8 nella tabella delle migrazioni, requisiti FR sulle commesse.

## 26 novembre 2026: pianificazione, esecuzione, audit (contratto A completo)

**Commit `d31eca6` (16:11)**
- **V9**: richieste di pianificazione con etichetta, calendario, fase, baseline e tempo; piani con variante
  (ECONOMIC, BALANCED, FAST), solver CP_SAT, confidenza e sintesi; assegnazioni in minuti di lavoro; storico delle
  decisioni (`plan_decision`).
- **V10**: ripianificazione (`reschedule_of`, `trigger_event`, `freeze_before`), profilo in uso, nota delle
  esecuzioni, piano delle segnalazioni, dataset e spec dei modelli.
- Seed **V103** (costo orario delle risorse) e **V104** (grafi di C-102…C-104, scadenze relative al giorno di
  applicazione, fermo della CNC 2, regole di setup acciaio e inox).
- **Pianificazione** (A.4): `POST /plan-requests` risponde 202 e il lavoro continua in background
  (`PlanningRunner`, dopo il commit): tre piani (ECONOMIC, BALANCED, FAST) e due baseline (ATC, EDD) chiesti al
  servizio AI; polling su `GET /plan-requests/{id}`; interpretazione del testo a regole (`/plan-requests/interpret`).
- **Scala in minuti di lavoro** (`WorkTimeScale`): giorni di turno, festività, fermi; blocco iniziale quando il
  periodo comincia a giornata iniziata.
- **Client del servizio AI** (`AiClient`): timeout, nuovo tentativo su errori di rete e 5xx; servizio non
  raggiungibile = richiesta FAILED e audit `AI_UNAVAILABLE`.
- **Gantt e decisioni** (A.5): Gantt per risorsa; APPROVE, REJECT, MODIFY con controllo degli spostamenti
  (`PlanChangeValidator`) e nuova versione del piano.
- **Ripianificazione** (A.4): nuova richiesta legata al piano approvato; attività già iniziate congelate; eventi
  RESOURCE_DOWN, URGENT_ORDER, DELAY.
- **Esecuzione e segnalazioni** (A.6): attività del giorno dell'operatore, START, PAUSE, RESUME, END con le regole di
  passaggio; segnalazioni e avvisi; KPI per settimana.
- **Modelli e audit** (A.7, A.8): stato del servizio AI, versioni attive; registro con hash sha256 di input e output.
- Scritture del catalogo: creazione e modifica di calendari, competenze, profili di dominio.
- `LocalTimeAsTextConverter` per gli orari dei turni (vedi sotto); `docker-java.properties` con
  `api.version=1.44` per Testcontainers con Docker Engine 29.
- Test: `PlanningApiTest` (con un servizio AI finto), `CatalogWriteApiTest`, `ExecutionStateTest`,
  `InterpretCodesTest`, `PlanChangeValidatorTest`, `PlanningContextTest`, `WorkTimeScaleTest`. **87 test, tutti
  verdi.**
- Difetti trovati dal primo `mvn test` e corretti lo stesso giorno:
  1. orari dei turni spostati di un'ora (Hibernate con `jdbc.time_zone: UTC` convertiva i TIME): converter in testo;
  2. errore 500 leggendo un grafo con durate nulle;
  3. salvataggio del grafo che lasciava le attività nuove non salvate (`TransientPropertyValueException`).

*Tesi:* implementazione (pianificazione, ripianificazione, esecuzione, indicatori, audit), tabella dei test (87),
paragrafo sui tre difetti, diagramma delle classi, sequence diagram di generazione ed esecuzione, colonna BE della
tabella dei requisiti, avanzamento nel capitolo del Gantt, V9 e V10 nella tabella delle migrazioni.

## 27 novembre 2026

**Commit `539d4e8` (09:41): container legato all'applicazione**
- Profilo `dev`: `lifecycle-management: start-and-stop`. Spring avvia il container MySQL all'avvio e lo ferma alla
  chiusura (`docker compose stop`, i dati restano nel volume). In VS Code un `postDebugTask` lo ferma anche col
  pulsante Stop, e `serverReadyAction` apre Swagger all'avvio (file in `.vscode`, fuori da git).

*Tesi:* guida per sviluppatori (avvio in locale).

**Non ancora committato: correzioni dopo le prove del frontend sul backend vero**

Segnalate da Mattia dopo aver provato tutte le aree del frontend sul backend reale.
- **V11**: `unavailability.planning_request_id` e `app_user.department`.
- Seed **V105**: competenze delle macchine (saldatrici, frese, cabina di verniciatura) e reparto dell'operatore.
- **Fermi delle ripianificazioni**: il fermo registrato da una ripianificazione è legato alla richiesta. Se la
  richiesta fallisce il fermo si cancella e la segnalazione torna aperta; una nuova ripianificazione dello stesso
  piano sostituisce il fermo dei tentativi precedenti.
- **Periodo della ripianificazione**: parte da adesso (o da `freezeBefore`, se è più avanti) anche quando il piano
  di partenza cominciava più tardi, quindi può anticipare il lavoro.
- **Commesse già pianificate** (`PlannedOrders`): possono entrare in una nuova richiesta se questa contiene tutte le
  commesse del loro piano approvato (altrimenti 422 `PLAN_NOT_COVERED`; piano in esecuzione: 422
  `ORDER_IN_EXECUTION`). Approvando il nuovo piano quello vecchio passa a SUPERSEDED (409 `PLAN_IN_EXECUTION` se nel
  frattempo è in esecuzione).
- **Interpretazione del testo**: periodo letto dalla richiesta («da oggi a venerdì prossimo», «dal 1 al 5 dicembre»,
  «dal 1/12 al 4/12», «entro il 10 dicembre», «a fine settimana»), «da oggi» a partire da adesso, codici in
  minuscolo, commesse già pianificate con l'avviso del piano che verrebbe sostituito.
- **Operatore**: `department` è il reparto dell'utente (prima era il nome della sua risorsa).
- Test nuovi: `InterpretPeriodTest` (5), un test di integrazione in `PlanningApiTest` (fermi, commesse pianificate,
  periodo della ripianificazione), controlli del reparto in `AuthApiTest` e `PlanningApiTest`.
  `mvn test` eseguito l'8 dicembre 2026 (già con il seed V106): 93 test, tutti verdi.

*Tesi, da aggiornare (i test passano dall'8 dicembre):*
- `later/06_implementation`: V11 nella tabella delle migrazioni (undici migrazioni); paragrafo sulla
  ripianificazione (periodo da adesso, fermo legato alla richiesta); commesse già pianificate; interpretazione del
  testo; tabella dei test con i nuovi totali; tra i difetti, quelli trovati dalle prove del frontend.
- `later/03_requirements`: nessun requisito nuovo; eventualmente una nota sulla nuova pianificazione di commesse già
  pianificate.
- `03_gantt`: l'integrazione tra frontend e backend è verificata su tutte le aree (prove di Mattia del 27/11).

## 7 dicembre 2026: nuova struttura della repo

*(senza commit)*
- La repo è divisa in `teoria/` (tesi, manuale), `progetto/` (Gantt, UML, mockup, presentazione), `code/` e `dati/`.
  Il backend passa da `src/backend` a **`code/backend`**: si avvia da lì (`.env`, `compose.yaml` e la working
  directory dell'IDE sono relativi a questa cartella). Nessuna modifica al codice Java.
- Il servizio AI si avvia ora con `uvicorn dispatcher.service:app --port 8000` da `code/ai` (prima
  `p06_ai.service` da `src/ai`): cambiano solo i commenti di `application.yml` e il README.

*Tesi:* `later/10_developer_guide` (struttura della repo e comandi).

## 8 dicembre 2026: scenario della demo

*(senza commit)*
- Seed **V106** (solo `dev` e test): scenario per la demo del 18 dicembre. Sei commesse nuove (C-105…C-110, acciaio
  e inox, due colori in verniciatura, scadenze strette a inizio settimana), scadenze di C-101…C-103 e fermo della
  CNC 2 riportati nella settimana dopo quella in cui il seed si applica, e la riga `model_version` della policy
  `m2-lgbm-1.0.0` già ACTIVE (le metriche su test soddisfano la regola di attivazione del pubblicatore).
- Motivo: con le sole C-101…C-104 i tre piani e le due regole davano lo stesso Gantt, e la pagina *Modello AI* non
  aveva un modello attivo.
- Prova del 8/12 col servizio AI con la policy (REQ-0002, testo «Pianifica C-101…C-103 e C-105…C-110 per la
  prossima settimana», cursori 5/5/2): tre piani con `solver = POLICY`. Economico: 2 commesse in ritardo, 150 min di
  setup. Bilanciato e Rapido (uguali): 2 in ritardo, 210 min di setup, costo stimato 4.250 €. ATC: 3 in ritardo,
  250 min di setup. EDD: 5 in ritardo, 230 min di setup. Il piano della policy lascia in ritardo solo C-108 e C-110
  (priorità bassa); in minuti non pesati però ATC ha un po' meno ritardo (840 contro 875), perché l'obiettivo è il
  ritardo pesato.
- README: riga di V106 e paragrafo sullo scenario; corretta la tabella dei seed (il testo di V104 era finito nella
  riga di V105).

*Tesi:* `later/06_implementation` (seed V106 nella tabella delle migrazioni), `later/07_evaluation` o
`03_gantt` (la demo del 18 dicembre, se se ne riportano i numeri).

## 9 dicembre 2026: niente CP-SAT né soglia di confidenza in `/models/status`

*(senza commit)*
- `GET /models/status` non restituisce più `cpSatAvailable` né `confidenceThreshold`, e `plansBySolver` conta solo
  `POLICY`, `ATC` ed `EDD` (contratto A.7, v1.2). Il backend non legge più `cp_sat_available` dal `/health` del
  servizio AI (B.3 lo dice solo informativo).
- Motivo: la pagina *Modello AI* mostrava "CP-SAT disponibile" e una catena di riserva "AI → CP-SAT → ATC → EDD"
  sotto il 60% di confidenza. Non è più vero: CP-SAT si usa solo offline come teacher, e il servizio restituisce il
  piano più economico tra policy e regole senza soglia (decisioni P5 e P6 della parte AI).
- Frontend (parte di Mattia, modifica concordata con Alessio): tolto il badge CP-SAT; la scheda della riserva ora si
  chiama "Da dove vengono i piani" e spiega la scelta tra policy e regole; corretto il testo "i nuovi piani usano il
  metodo di riserva" quando il servizio AI è giù (in realtà la richiesta fallisce con `AI_UNAVAILABLE`).
- `PlanningApiTest` controlla che i due campi e `plansBySolver.CP_SAT` non ci siano più. `mvn test` del 9 dicembre:
  93 test, tutti verdi; `npm run build` e `npm run lint` del frontend senza errori.

*Tesi:* nessun capitolo cita i due campi; `later/05b_functionalities` (tabella delle pagine) parla ancora di
"fallback chain" per la pagina del modello: è di Mattia.

## 10 dicembre 2026: prova di approvazione e ripianificazione sullo scenario della demo

*(senza commit)*
- Provato per la prima volta via API, sullo scenario V106, il percorso richiesta → tre piani → approvazione →
  guasto segnalato dall'operatore → ripianificazione → approvazione del nuovo piano (`scripts/demo_e2e.py` nella radice
  della repo). Funziona: il piano di partenza passa a `SUPERSEDED`, il nuovo è `APPROVED`, l'avviso si chiude, il
  Gantt nuovo non ha barre sulla risorsa ferma. Su fallimento il fermo si cancella e l'avviso torna aperto.
- **Baseline senza piano non più restituite.** Dopo un guasto EDD può non trovare un piano e arrivava con
  `kpis: null`, mentre contratto e frontend si aspettano sempre i KPI (la tabella di confronto sarebbe andata in errore: visto leggendo il codice, non provato nel browser).
  `PlanningService.baselinesWithKpis` le filtra in uscita; nel database restano. Contratto A.4 aggiornato.
- **Interpretazione senza codici.** Se il testo non nomina commesse si propongono tutte quelle aperte, come prima,
  ma ora lo dice una riga in `preferences`: prima sembrava che la richiesta ereditasse le commesse della precedente.
- **Fermi su più giorni** nei vincoli dell'interpretazione: il testo riporta il giorno di fine
  (`InterpretService.span`); prima si leggeva «gio 10 dic, 17:41 – 17:00».
- Test nuovi: `InterpretSpanTest` (2), `BaselinesWithKpisTest` (2), un caso in `PlanningApiTest`.
- `scripts/demo.sh` nella radice: avvia OrbStack, MySQL (`docker start`, mai `down -v`), servizio AI, backend e frontend se
  non rispondono; controlla login e modello caricato; dice se il DB va ricreato (lunedì di V106 rispetto a oggi) e
  se contiene fermi o approvazioni delle prove.

*Tesi:* `later/06_implementation` (ripianificazione provata da capo a fondo; baseline senza piano).

## 10 dicembre 2026: durate stimate da M1 (FR-28) e circuit breaker (contratto B.4)

*(senza commit)*
- **FR-28.** La ProblemSpec porta `activities[].features.activity_type` (il nome dell'attività), che M1 usa per
  stimare (provato sul servizio vero: `/validate` e `/optimize` la accettano). Il backend legge
  `context_adjustments`: le stime `M1_ESTIMATE` sul modo scelto vanno in `assignment.estimate_p10_min` e
  `estimate_p90_min` (colonne già in V4, nessuna migrazione) e il Gantt le restituisce in `bars[].estimate.low` e
  `.high`; le versioni MODIFY le conservano (`PlanAssembler.estimatesOf`). La quantità (`features.quantity`) non c'è:
  servirebbe una colonna nuova (V12) e un campo nel contratto A.3, in attesa di decisione. Il modello M1 pubblicato
  non è su questo computer: provato solo con il server finto di `PlanningApiTest`, che ora risponde come M1 (60 min,
  intervallo 45–80) dove la durata manca. Aperto: si salva la stima del solo modo scelto; per gli altri modi senza
  durata le `durations` del Gantt e il controllo di MODIFY usano ancora la durata della barra o la media.
- **Circuit breaker** (Resilience4j 2.3.0, solo `resilience4j-circuitbreaker`): apre al 50% di errori sulle ultime 20
  chiamate a `/optimize`, riprova dopo 30 s con una chiamata di prova; da aperto la richiesta fallisce subito con
  `AI_UNAVAILABLE`. I 4xx non contano. Nuovo tentativo dopo 500 ms **solo su 503 e timeout**, come da contratto
  (prima su tutti i 5xx e sugli errori di rete, senza attesa). Proprietà nuove: `flowsync.ai.retry-backoff`,
  `breaker-window`, `breaker-wait`.
- Test nuovi: `AiClientTest` (5: 503 riprovato, 500 no, 4xx non apre il circuito, circuito aperto e richiuso,
  riconoscimento dei timeout), `EstimatesOfTest` (2), controlli sulle stime in `PlanningApiTest`.

*Tesi:* `later/06_implementation` (client del servizio AI con circuit breaker; durate stimate nel Gantt),
`later/03_requirements` (FR-28: parziale, manca la quantità).

## 10 dicembre 2026: LLM locale per leggere la richiesta (A.4), spento di default

*(senza commit)*
- `POST /plan-requests/interpret` può far leggere il testo a un **LLM locale** con API compatibile OpenAI (LM Studio
  o Ollama, per esempio Gemma 3 4B): `planning/llm/LlmReader`, proprietà `flowsync.llm.*` (`enabled`, `base-url`,
  `model`, `timeout`, `max-tokens`; variabili `LLM_ENABLED`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_TIMEOUT`). **Spento di
  default**: senza `LLM_ENABLED=true` non si crea nemmeno il client e la demo resta quella a regole.
- L'LLM estrae solo l'intenzione: commesse, periodo, tre preferenze (straordinari, puntualità, setup). Il prompt gli
  dà un calendario già calcolato (28 giorni, «questa» e «prossima settimana») e l'elenco delle commesse; la risposta
  è vincolata a uno schema JSON (`response_format: json_schema`, temperatura 0). Vincoli, scadenze, fermi e dati
  mancanti restano calcolati dal backend sul database.
- Controlli campo per campo: i codici che non esistono si scartano (e lo si dice in `preferences`); un periodo nel
  passato, rovesciato o più lungo di due mesi si scarta e vale quello delle regole; se l'LLM non risponde entro il
  timeout (20 s) o la risposta non si legge, vale tutta la lettura a regole. Con l'LLM acceso `preferences` dice
  sempre chi ha letto la richiesta. Il formato della risposta (A.4) non cambia: niente da cambiare nel frontend.
- La chiamata all'LLM sta fuori dalla transazione del database (`TransactionTemplate` in sola lettura dopo la
  chiamata). `InterpretService.fromDates` è estratto da `period` e lo usano regole e LLM.
- Test nuovi: `LlmInterpretApiTest` (4, con un LLM finto: lettura usata e codice inventato scartato, periodo nel
  passato, risposta illeggibile, LLM lento), `LlmReaderTest` (4), `InterpretLlmPeriodTest` (1). `mvn test`: 114 verdi.
  Provato poi con **Gemma 4 12B** (`gemma-4-12b-it`) su un altro PC via LM Link di LM Studio: legge bene «tutte
  tranne C-104 e C-110 da martedì a giovedì della settimana prossima» (33 s) e «entro venerdì 18, urgenti» (42 s).
  Gemma 4 ragiona prima di rispondere e il ragionamento non si spegne da API: attesa portata a 180 s (con 6 richieste
  insieme si arriva a 95 s; con 60 s due su sei ricadevano sulle regole) e token a 2000
  (con 400 la risposta restava vuota). Un periodo con solo la fine parte da oggi, con solo l'inizio dura cinque
  giorni lavorativi, come nelle regole. `mvn test`: 115 verdi.

*Tesi:* `later/06_implementation` (interpretazione con LLM locale e ricaduta sulle regole), `05_architecture`
(l'LLM sostituisce le regole senza cambiare il contratto).

## 10 dicembre 2026: database vuoto (profilo `vuoto`) e commesse descritte all'LLM

*(senza commit)*
- Profilo Spring **`vuoto`**, sempre con `dev` (`-Dspring-boot.run.profiles=dev,vuoto`, oppure `./scripts/demo.sh --vuoto`):
  Flyway applica le migrazioni e `db/seed-vuoto/V100__utenti_e_profili.sql` (utenti di prova, profili FACTORY, PA e
  PROJECT, versione attiva di M2) invece del seed dell'officina. Risorse e commesse si caricano via API. I due seed
  non si mescolano: per passare dall'uno all'altro si ricrea il database (`scripts/demo.sh` controlla e lo dice).
- L'LLM dell'interpretazione riceve per ogni commessa anche descrizione e cliente, così capisce «tranne la libreria
  dello Studio Ferri» (provato con Gemma 4 12B).
- **M1 registrato come attivo** (contratto C): seed `V107__m1_context_attivo.sql` (officina) e
  `seed-vuoto/V101__m1_context_attivo.sql` (database vuoto). Prima in `model_version` c'era solo M2: M1 lavorava
  (stime nel Gantt) ma `GET /models/active` dava `context: null` e la pagina «Modello AI» non lo mostrava. Metriche
  da `dati/modelli/m1-context/meta.json` (validazione FACTORY: copertura dell'intervallo 0,8578, errore mediano
  relativo 0,4416, 816 stime); MAPE e tempo di inferenza non ci sono e non si inventano. Fuori dallo sviluppo la riga
  la deve scrivere la pubblicazione di M1, come fa quella di M2 (`model_version.sql`): da dire a Leonardo.

*Tesi:* `later/06_implementation` (dominio diverso caricato senza toccare il codice).

## 16 dicembre 2026: richieste anche in inglese

**Commit `6c0c5be`**
- `POST /plan-requests/interpret` legge la richiesta in **italiano o in inglese**, con le regole e con l'LLM.
- Regole: `InterpretService.fromEnglish` riscrive le espressioni di tempo inglesi nelle forme italiane che il parser
  già riconosce («from tuesday to next friday» → «da martedì a venerdì prossimo», «by december 18th» → «entro 18
  dicembre», «from 15 to 17 december» e «december 15-17» → «dal 15 al 17 dicembre», «next week», «this week», «end of
  the week/month», «today», «tomorrow»). Le date in cifre restano giorno/mese, come in italiano. Parole chiave dei pesi
  anche in inglese: *overtime*, *extra hours*; *on time*, *deadline*, *due date*, *late*, *delay*, *urgent*, *asap*;
  *setup*, *changeover*. Intervalli di codici anche con *to* e *through* («C-101 to C-104»).
- LLM: il prompt dice che la richiesta può essere in italiano o in inglese e il calendario dà ogni giorno nelle due
  lingue («2026-12-11 venerdì 11 dicembre 2026 (domani) / Friday 11 December 2026 (tomorrow)»). Non ancora provato con
  Gemma 4 su richieste in inglese.
- Le risposte (periodo, vincoli, preferenze, domande) restano in italiano, come l'interfaccia.
- Test nuovi: `InterpretEnglishTest` (5) e `PlanningApiTest.aRequestInEnglishIsReadByTheRules`; `LlmReaderTest`
  controlla il calendario bilingue. `mvn test`: 121 verdi.

*Tesi:* `later/06_implementation` (interpretazione bilingue), `later/03_requirements` se il requisito della lingua
della richiesta è elencato.

## 16 dicembre 2026: piano economico = meno euro, piano rapido = finisce prima

**Commit `4a8b866`** (servizio AI: `f44116c`; frontend: `c342201`)
- Prima il piano ECONOMIC privilegiava i pochi setup e non i soldi: nella demo era il più caro dei tre (4.328 € contro
  4.304 e 4.260), perché il costo in euro era solo un KPI calcolato dopo e il servizio AI non conosceva i costi orari.
- Nuova impostazione `flowsync.ai.cost-objective` (`AI_COST_OBJECTIVE`, default `false`). Accesa:
  - ECONOMIC chiede `{"cost": 1.0}`: il piano che costa meno in euro, senza guardare il resto;
  - FAST chiede `{"makespan": 1.0}`: il piano che finisce prima, senza guardare i soldi;
  - BALANCED non cambia: segue gli slider del pianificatore;
  - le spec con la voce `cost` portano `resources[].cost_per_hour` (solo le risorse con un costo impostato).
- Spenta, pesi e ProblemSpec restano byte per byte quelli di prima: il servizio AI di oggi rifiuta i campi che non
  conosce (`cost_per_hour` → 422) e ignorerebbe la voce `cost`. Si accende quando il servizio AI la supporta
  (contratto B.1 v1.3, proposta in `CONTRATTI_API.md`).
- `PlanAssembler.objectiveWeights(variant, sliders, costObjective)`: normalizza solo le voci presenti
  (`OBJECTIVE_KEYS` = makespan, ritardo pesato, setup, costo).
- Test nuovi in `PlanningContextTest`: i pesi a interruttore spento sono esattamente quelli di `VARIANT_WEIGHTS` del
  servizio AI; a interruttore acceso ECONOMIC e FAST hanno una sola voce e BALANCED non cambia; i costi orari partono
  solo con la voce `cost`. `mvn test`: 124 verdi.

- **Poi, lo stesso giorno: acceso di default** (`AI_COST_OBJECTIVE:true`), perché il servizio AI ora supporta la
  voce `cost` (decisione P9 in `code/ai/docs/decisioni.md`). Prova sulla richiesta della demo: Economical 4.163 €
  (il più basso; 6 commesse in ritardo), Balanced 4.304 € e Fast 4.260 € identici a prima, Fast il più rapido
  (2,9 giorni). Il costo calcolato dal servizio AI (4.163,17 €) coincide con quello del backend. Ripianificazione con
  la S1 ferma: nessun ritardo, Economical 4.070 €. `mvn test`: 124 verdi anche con l'interruttore acceso.

*Tesi:* `later/05_architecture` (obiettivi dei tre piani), `later/06_implementation` (pesi delle varianti, contratto
B v1.3). Il costo in euro diventa una voce dell'obiettivo, non più solo un KPI.
