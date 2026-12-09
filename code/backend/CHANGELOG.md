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
