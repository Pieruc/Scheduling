# FlowSync – AI-Production Scheduling Optimization

Progetto P06 del corso *Complex System Design* (Università di Camerino, a.a. 2026/27).

FlowSync è una piattaforma web che aiuta il pianificatore a decidere **chi fa cosa e quando**:
assegna le attività delle commesse alle risorse (macchine, persone, stanze) rispettando
precedenze, turni, indisponibilità e scadenze. **L'AI propone, il pianificatore decide**: per
ogni richiesta il sistema prepara **3 piani** (economico, bilanciato, veloce), li confronta con
le regole classiche **ATC** ed **EDD**, e un piano entra in esecuzione solo dopo l'approvazione.

Il modello è generico: lo stesso motore serve una fabbrica (job shop flessibile), un ufficio
della pubblica amministrazione (pratiche tra uffici) o un progetto (RCPSP), cambiando solo il
**profilo di dominio**.

## Team

| Chi | Parte |
|---|---|
| Leonardo Pierucci | AI e dati: generatore di istanze, dispatcher, regole EDD/ATC, teacher CP-SAT, modelli M1 e M2, servizio AI |
| Alessio Brutti | Backend e database: Spring Boot, MySQL, Flyway, sicurezza, client verso l'AI |
| Mattia Brizi | Frontend: React, grafo delle attività, Gantt delle risorse, dashboard |

## Architettura in breve

```
 Frontend (React) ──[A: REST /api/v1, JWT]──> Backend (Spring Boot) ──> MySQL
                                                   │
                                  [B: REST interna /optimize, ProblemSpec]
                                                   v
                                     Servizio AI (Python, FastAPI)
                                       M1 Context (stima durate) + M2 Policy (costruisce il piano)
                                       fallback: CP-SAT → ATC → EDD

 Pipeline di training (offline) ──[C: model_version]──> MySQL
 Convertitori benchmark ──[D: schema istanze]──> generatore / dataset
```

- Il **frontend non parla mai con l'AI**: tutto passa dal backend (sicurezza, audit, errori in un posto solo).
- **Training e inferenza sono separati**: CP-SAT si usa solo offline come "insegnante"; in esercizio risponde il modello.
- I contratti tra le parti sono in [`CONTRATTI_API.md`](CONTRATTI_API.md).

## Stato (27 novembre 2026)

| Parte | Fatto | Da fare |
|---|---|---|
| **Frontend** | Tutte le schermate del mockup su backend finto (MSW): dashboard, commesse con grafo delle attività, nuova pianificazione con lettura della richiesta a parole, confronto dei 3 piani con ATC/EDD, elenco piani, Gantt delle risorse con approvazione/modifica/rifiuto, ripianificazione dopo una segnalazione, vista operatore, configurazione, modello AI, audit, login con ruoli, registrazione e gestione utenti. **Tutte le aree provate sul backend vero** (login e utenti, configurazione, commesse, pianificazione e ripianificazione, operatore, avvisi, KPI, modello AI, audit); il backend finto resta per lavorare senza Spring | Prove con un modello AI pubblicato (oggi i piani li fanno le regole di riserva) |
| **Backend** | Schema MySQL (Flyway), login JWT con refresh, registrazione con approvazione, configurazione, commesse e grafo di processo, richieste con 3 piani, Gantt, decisioni, ripianificazione, esecuzione, avvisi e segnalazioni, KPI, modelli, audit, client verso l'AI | Una ripianificazione salva il fermo nella risorsa anche se fallisce, e una correzione non sostituisce il fermo precedente; nei dati demo le macchine non hanno competenze, quindi l'operatore non vede le sue attività |
| **AI** | Schema delle istanze, convertitori dei benchmark (579 istanze), generatore FACTORY/PA, dispatcher, regole EDD/ATC, verifica di ammissibilità, teacher CP-SAT, dataset con 23 feature | Addestramento di M2 (pilota contro ATC) e di M1, servizio FastAPI, lettura della richiesta a parole (LLM) |
| **Integrazione** | Contratti concordati; il frontend lavora sugli stessi formati | Docker Compose di tutto il sistema, prove end-to-end |

## Struttura della repo

```
Scheduling/
├── README.md, CONTRATTI_API.md
├── teoria/        Tesi/ (relazione LaTeX), ManualeUtente/
├── progetto/      GANTT/, UML/ (Visual Paradigm), FE_Mockups/, Presentazione/, immagini/, note/
├── code/
│   ├── ai/        dispatcher/ (nucleo, regole, servizio), m1/ (contesto), m2/ (policy)
│   ├── backend/   Spring Boot, MySQL
│   └── frontend/  React, Vite
└── dati/          istanze, soluzioni del teacher, dataset (fuori da git)
```

## Avvio

**Frontend** (Node.js 22): parte con il backend finto, non serve altro.

```bash
cd code/frontend
npm install
npm run dev          # http://localhost:5173
```

Per usare il backend vero (le chiamate a `/api` vanno già a `localhost:8080`) creare
`code/frontend/.env.development.local`, che non si versiona:

```bash
VITE_REAL_AREAS=all     # oppure solo alcune: auth,config,orders,planning,operator,models,audit
```

Le aree non elencate restano sul backend finto. Dopo aver cambiato il file va riavviato `npm run dev`.
Con il backend vero gli account sono gli stessi (`pianificatore`, `operatore`, `amministratore`,
password `demo`), ma i campi non si possono lasciare vuoti.

**Backend** (Java 21, Maven, Docker Desktop acceso): il profilo `dev` avvia anche MySQL.

```bash
cd code/backend
cp .env.example .env         # mettere un JWT_SECRET (es. openssl rand -base64 48)
mvn spring-boot:run -Pdev    # http://localhost:8080, Swagger su /swagger-ui.html
```

Se la porta 3306 è già occupata (es. da XAMPP), in `.env` mettere `DB_PORT=3307`.

**AI** (Python 3.11+): vedi [`code/ai/README.md`](code/ai/README.md) per convertitori, generatore,
baseline e dataset.

```bash
cd code/ai
python -m venv .venv && .venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest
```

## Utenti di prova

Uguali in frontend e backend (solo sviluppo):

| Utente | Ruolo | Dove entra |
|---|---|---|
| `pianificatore` | PLANNER | Dashboard: commesse, pianificazione, piani |
| `operatore` | OPERATOR | Le sue attività di oggi |
| `amministratore` | ADMIN | Dashboard, configurazione, audit |

Password: `demo`. Con il backend finto del frontend si entra anche lasciando i campi vuoti
(come pianificatore).

## Documenti

| Documento | Contenuto |
|---|---|
| [`teoria/Tesi/`](teoria/Tesi/) | Relazione in LaTeX (inglese), scritta mentre il progetto va avanti: ogni capitolo dice cosa è fatto. [`CRONOLOGIA.md`](teoria/Tesi/CRONOLOGIA.md) registra cosa è successo e quando, e cosa manca ancora nella tesi. I capitoli *User guide* e *Developer guide* sono il manuale d'uso e la guida per chi sviluppa ed estende FlowSync |
| [`CONTRATTI_API.md`](CONTRATTI_API.md) | Contratti tra frontend, backend, AI e pipeline |
| [`progetto/UML/Spiegazione_architettura_VPP.txt`](progetto/UML/Spiegazione_architettura_VPP.txt) | Spiegazione del diagramma dei componenti (Visual Paradigm) |
| [`code/frontend/FRONTEND_STRUTTURA.md`](code/frontend/FRONTEND_STRUTTURA.md) | Struttura e scelte del frontend |
| [`code/backend/README.md`](code/backend/README.md) | Database, migrazioni, endpoint, test del backend |
| [`code/ai/README.md`](code/ai/README.md), [`code/ai/docs/`](code/ai/docs/) | Parte AI: stato, comandi, decisioni, esperimenti |
| [`progetto/FE_Mockups/`](progetto/FE_Mockups/) | Mockup HTML delle schermate (v2) |
| [`progetto/GANTT/`](progetto/GANTT/) | Piano di progetto (versioni del diagramma di Gantt, indicativo) |
| `progetto/UML/` (`ProductionSchedulingOptimization.vpp`, `FlowSync_SequenceDiagrams_VP.xml`) | Modelli UML (Visual Paradigm) |

Si lavora direttamente su `main`; i messaggi di commit iniziano con l'area toccata
(`frontend:`, `AI:`, `thesis:`, …).
