# FlowSync in locale: avviare tutto, pulire il database, provare un esempio

Scritta e provata il 10 dicembre 2026 su macOS (Apple M1). Tutti i comandi partono dalla cartella della repo
(`Scheduling/`), salvo dove scritto.

## I servizi

| Servizio | Porta | Cosa fa | Dove |
|---|---|---|---|
| MySQL 8.4 | 3306 | database (container `flowsync-mysql`) | `code/backend/compose.yaml` |
| Servizio AI | 8000 | contratto B: M1 stima le durate mancanti, M2 (policy) costruisce i piani, confronto con ATC/EDD | `code/ai` |
| Backend | 8080 | API REST del frontend, chiama il servizio AI; Swagger su `/swagger-ui.html` | `code/backend` |
| Frontend | 5173 | interfaccia web | `code/frontend` |
| Visore M2 (facoltativo) | 8765 | decisioni della policy dal vivo | `code/ai/m2/trace_view.py` |

Utenti di prova: `pianificatore`, `operatore`, `amministratore`, password `demo`. In sviluppo nella pagina di
login si può lasciare tutto vuoto per entrare come pianificatore.

## Una volta sola: prerequisiti

- Docker acceso: OrbStack (`open -a OrbStack`) o Docker Desktop.
- Java 21 e Maven, Node.js 22, Python 3.11+ e `jq` (`brew install jq`, solo per `scripts/esempio.sh`).
- Python, con gli extra del servizio e di LightGBM (M1 e M2 sono modelli LightGBM):

  ```bash
  cd code/ai
  python3 -m venv .venv
  .venv/bin/python -m pip install -e ".[dev,service,train]"
  ```

- Backend: `cp code/backend/.env.example code/backend/.env`, poi in `.env` metti le password del database e
  `JWT_SECRET` (`openssl rand -base64 48`).
- Frontend: `cd code/frontend && npm install`.
- Modelli: M1 è in git (`dati/modelli/m1-context/`, decisione X13). M2 (`dati/modelli/pubblicati/m2-lgbm-1.0.0/`)
  no: va copiato a mano in quella cartella.

## Avviare tutto

### Il modo più rapido: `./scripts/avvia.sh` e `./scripts/ferma.sh`

```bash
./scripts/avvia.sh                    # database vuoto (solo utenti) + LLM; apre il browser; il database resta
./scripts/avvia.sh officina           # l'officina della demo, con LLM; ricrea il database a ogni avvio
./scripts/avvia.sh --senza-llm        # senza LLM (si combina con officina)
./scripts/ferma.sh                    # spegne tutto, i dati restano
./scripts/ferma.sh --pulisci          # spegne e cancella il database (chiede conferma)
```

`avvia.sh` è `scripts/demo.sh` con le opzioni già scelte; `ferma.sh` spegne frontend, backend, MySQL, servizio AI, visore
di M2 e server di LM Studio su questo Mac (il modello caricato sul PC resta).

### Il modo rapido: `./scripts/demo.sh`

```bash
./scripts/demo.sh                  # ricrea il database, avvia quello che non risponde e controlla tutto (regole)
./scripts/demo.sh --llm            # tutto, più l'LLM locale che legge la richiesta (LM Studio, anche via LM Link)
./scripts/demo.sh --llm --tieni-db # come sopra ma senza ricreare il database (un servizio caduto durante la demo)
./scripts/demo.sh --check [--llm]  # controlla soltanto: non avvia e non cancella niente
LLM_MODEL=qwen3.8-27b ./scripts/demo.sh --llm   # un altro modello offerto da LM Studio (default gemma-4-12b-it)
```

Con `--llm` lo script controlla LM Link, avvia il server di LM Studio se è spento (`lms server start`), verifica che
il modello ci sia e avvia il backend con `LLM_ENABLED=true`. Passando da `./scripts/demo.sh` a `./scripts/demo.sh --llm` (o al
contrario) con `--tieni-db` riavvia il backend nella modalità giusta, se l'aveva avviato lui; se l'hai avviato tu a mano,
avvisa e non lo tocca. Il modello va caricato in LM Studio prima (sul PC, se si usa LM Link).

**Ogni avvio ricrea il database da capo** (dal 16 dicembre): ferma il backend acceso, cancella container e volume di
MySQL (`docker compose down -v`) e lo riavvia vuoto; il backend riapplica migrazioni e seed. Così lo scenario della
demo cade sempre nella «prossima settimana» e non restano piani approvati, fermi o richieste delle prove. Con
`--tieni-db` il database non si tocca: serve solo per riavviare un servizio caduto senza perdere quello che si è fatto.
Poi avvia OrbStack se serve, il servizio AI con M1 e M2, il backend e il frontend, e aspetta che rispondano.
Controlla che il login funzioni e che `/health` carichi `m1-context-2.0.0` e `m2-lgbm-1.0.0`. Alla fine: «Tutto pronto: http://localhost:5173». I log dei servizi
avviati da qui sono in `$TMPDIR/flowsync-demo/`, e i servizi restano accesi dopo la fine dello script.

### A mano, un terminale per servizio

Utile per vedere i log in diretta. L'ordine conta: servizio AI e backend prima del frontend.

```bash
# 1. servizio AI, con M1 e M2
cd code/ai
FLOWSYNC_CONTEXT_MODEL="$(cd ../../dati/modelli/m1-context && pwd)" \
FLOWSYNC_POLICY_MODEL="$(cd ../../dati/modelli/pubblicati/m2-lgbm-1.0.0 && pwd)" \
    .venv/bin/python -m uvicorn dispatcher.service:app --port 8000
# controllo: curl localhost:8000/health  ->  "policy":"m2-lgbm-1.0.0","context":"m1-context-2.0.0"
```

```bash
# 2. backend: avvia da solo il container MySQL (profilo dev) e applica migrazioni e seed
cd code/backend
mvn spring-boot:run -Pdev
```

```bash
# 3. frontend sul backend vero
cd code/frontend
VITE_USE_MOCKS=false npm run dev -- --port 5173 --strictPort
```

```bash
# 4. facoltativo: decisioni di M2 dal vivo. Al servizio AI (punto 1) aggiungi
#    FLOWSYNC_M2_TRACE=../../dati/tracce/m2.jsonl   poi:
cd code/ai
.venv/bin/python -m m2.trace_view ../../dati/tracce/m2.jsonl      # http://localhost:8765
```

Senza `FLOWSYNC_CONTEXT_MODEL` il servizio funziona lo stesso, ma le durate mancanti hanno una stima di default
(60 minuti, senza intervallo). Senza `FLOWSYNC_POLICY_MODEL` i piani li fanno solo ATC ed EDD.

### Fermare

`Ctrl+C` nei terminali. Se li ha avviati `scripts/demo.sh`, ferma i processi in ascolto sulle porte:

```bash
kill $(lsof -tiTCP:8080 -sTCP:LISTEN)    # backend (Spring ferma anche il container MySQL)
kill $(lsof -tiTCP:8000 -sTCP:LISTEN)    # servizio AI
kill $(lsof -tiTCP:5173 -sTCP:LISTEN)    # frontend
kill $(lsof -tiTCP:8765 -sTCP:LISTEN)    # visore M2
```

Il processo `mvn` che aveva avviato il backend si chiude da solo quando il backend si ferma.

## Pulire il database

Cancella **tutti** i dati di sviluppo (commesse create, richieste, piani, fermi, utenti registrati). Al riavvio si
ricrea dai seed: utenti di prova, officina, commesse C-101…C-110, scenario della demo.

```bash
./scripts/demo.sh            # ferma il backend, cancella container e volume, riavvia: Flyway riapplica tutto
```

A mano, senza lo script:

```bash
kill $(lsof -tiTCP:8080 -sTCP:LISTEN)     # 1. ferma il backend
cd code/backend && docker compose down -v # 2. cancella container e volume
cd ../.. && ./scripts/demo.sh                     # 3. riavvia: Flyway riapplica tutto (circa 20 s)
```

Le date dello scenario della demo (seed V106) partono dal lunedì dopo il giorno in cui il database viene ricreato.

## Provare un esempio

### Con lo script, in un comando

```bash
./scripts/esempio.sh            # commessa C-201
./scripts/esempio.sh C-202      # un altro codice: ogni codice si crea una volta sola
```

Crea la commessa con il suo grafo: Taglio (LASER, 90 min) → Fresatura (CNC1 120 min o CNC2 140 min) →
Verniciatura (PAINT, **durata non inserita**) → Collaudo (QC, 45 min). La scadenza è giovedì della prossima
settimana alle 17. Poi la pianifica come il frontend: interpretazione del testo, richiesta, attesa. Stampa i tre
piani, le regole ATC ed EDD e il Gantt del piano consigliato, con la durata della verniciatura stimata da M1.
Risultato del 10 dicembre:

```
   PLAN-0005 BALANCED POLICY fine 409 min, in ritardo 0, setup 0 min, 403 €
   C-202/V su PAINT: 210–364  ← stima M1 154 min (58–419)
```

Alla fine stampa il link per aprire la richiesta nel frontend e approvarla.

### Dal frontend, a mano

1. **Commesse → Nuova commessa**: codice, cliente, profilo FACTORY, scadenza, priorità.
2. Nel dettaglio della commessa, **Aggiungi attività**: per ognuna nome, risorse ammesse e durata. Lasciando vuota
   una durata la stima M1. Poi le precedenze, e salva.
3. **Pianifica questa commessa**, oppure **Nuova pianificazione** scrivendo per esempio «Pianifica la commessa
   C-203 per la prossima settimana» → **Interpreta** → **Genera i 3 piani**.
4. Si apre il confronto dei tre piani con ATC ed EDD. **Apri nel Gantt** e clic su una barra: per le durate stimate
   si legge «Stima AI (M1)» con l'intervallo. **Approva** per mandarlo in esecuzione.

### Via API (Swagger o curl)

Le stesse chiamate di `scripts/esempio.sh`, nel formato del contratto (`CONTRATTI_API.md`, A.1, A.3, A.4):

1. `POST /api/v1/auth/login` con `{"username":"pianificatore","password":"demo"}`; il token va nell'header
   `Authorization: Bearer …`.
2. `POST /api/v1/orders`: la commessa.
3. `PUT /api/v1/orders/{id}/process-graph`: attività, modi (risorse e durate, `null` = da stimare) e precedenze.
4. `POST /api/v1/plan-requests/interpret` con il testo, poi `POST /api/v1/plan-requests` con periodo, commesse e
   pesi restituiti. La risposta è 202 con l'id della richiesta.
5. `GET /api/v1/plan-requests/{id}` finché lo stato non è più `PENDING`; poi `GET /api/v1/plans/{id}/gantt`.

Swagger, con tutte le chiamate provabili dal browser: http://localhost:8080/swagger-ui.html.

### Un esempio che resti anche dopo la pulizia del database

Le commesse create come sopra spariscono con `docker compose down -v`. Per averle sempre vanno scritte in un seed
nuovo (`code/backend/src/main/resources/db/seed/V107__…sql`). Un seed già applicato non si modifica mai: si
aggiunge sempre un file nuovo. Come scriverlo è spiegato in `scenario_demo.md`, Passo 6.

## Un impianto diverso, caricato dall'LLM

Database senza l'officina della demo (solo utenti di prova, profili di dominio e modello M2 attivo) e impianto
descritto a parole, letto dall'LLM e caricato via API:

```bash
./scripts/demo.sh --vuoto --llm                                    # ricrea il database: profili dev,vuoto, seed db/seed-vuoto
./scripts/impianto_llm.py progetto/note/impianto_mobilificio.md    # Gemma legge, lo script controlla e carica
./scripts/impianto_llm.py --da-json dati/impianti/impianto_mobilificio.json   # ricarica senza LLM (dopo una pulizia)
```

`scripts/impianto_llm.py` chiede all'LLM prima l'impianto (competenze, calendari, risorse, codici delle commesse), poi una
commessa per volta (4 in parallelo): in una sola chiamata Gemma 4 12B ragionava per 16.000 token senza rispondere.
Ogni risposta è vincolata a uno schema JSON; lo script controlla riferimenti, codici, turni, date e competenze e, se
qualcosa non torna, non carica niente. `--dry-run` legge e controlla soltanto.

Provato il 10 dicembre con il mobilificio inventato di `impianto_mobilificio.md`: lettura in 4 minuti e mezzo, tutto
corretto (4 competenze, 2 calendari, 9 risorse, 5 commesse con fasi, alternative e le due durate da stimare). Poi la
richiesta «Pianifica la settimana prossima tutte le commesse del mobilificio, tranne la libreria dello Studio Ferri
che può aspettare. Il tavolo e il bancone sono urgenti» letta da Gemma in 24 s (M-301, M-302, M-303, M-305;
puntualità 9) e tre piani senza ritardi; M1 ha stimato le due verniciature (138 e 119 minuti).

Per tornare all'officina della demo basta `./scripts/demo.sh` senza `--vuoto`, che ricrea il database. Con `--tieni-db` lo
script si accorge se il database è dell'altro tipo e dice cosa fare.

## LLM locale per leggere la richiesta (facoltativo)

Spento di default: la richiesta la leggono le regole del backend, come nella demo. Provato il 10 dicembre con
**Gemma 4 12B** (`gemma-4-12b-it`) sul PC di casa, raggiunto da questo Mac con **LM Link** di LM Studio.

1. LM Link collegato: `lms link status` deve dare il PC «connected».
2. Server di LM Studio su questo Mac: `lms server start`. I modelli del PC compaiono qui:
   `curl localhost:1234/v1/models` (per esempio `gemma-4-12b-it`).
3. Backend con l'LLM acceso, in `code/backend/.env` oppure davanti al comando:

   ```bash
   cd code/backend
   LLM_ENABLED=true LLM_MODEL=gemma-4-12b-it mvn spring-boot:run -Pdev
   ```

4. In «Nuova pianificazione», dopo «Interpreta», tra le preferenze compare «Richiesta letta dall'LLM locale (…)»;
   se l'LLM è spento, lento o sbaglia, «LLM locale non disponibile: richiesta letta con le regole». Il motivo è nel
   log del backend («LLM non disponibile, uso le regole: …»).

Cosa si è visto (10 dicembre, Gemma 4 12B):

| Testo | Risultato | Tempo |
|---|---|---|
| «Pianifica tutte le commesse aperte tranne la C-104 e la C-110 da martedì a giovedì della settimana prossima, cercando di non fare straordinari» | 8 commesse (senza C-104 e C-110), 15–17 dicembre, straordinari 8 | 33 s |
| «Mi servono la 101 e la 102 entro venerdì 18, sono urgenti» | C-101 e C-102, da domani al 18, puntualità 9 | 42 s |

Seconda prova, 6 richieste mandate insieme (con 4 in parallelo sul PC ognuna impiega 45–95 s), tutte lette
correttamente dall'LLM:

| Testo | Risultato |
|---|---|
| «Pianifica dalla C-101 alla C-105 dal 15 al 17 dicembre» | C-101…C-105, 15–17 dicembre |
| «Pianifica tutto quello che è aperto per questa settimana» | le 10 aperte, fino a venerdì (giovedì sera: solo venerdì 11) |
| «Non includere la C-102; pianifica le altre aperte entro il 22 dicembre, la puntualità è fondamentale» | 9 commesse senza C-102, fino al 22, puntualità 9 |
| «Pianifica la C-999 la prossima settimana» | nessuna commessa, «C-999 non trovata», 14–18 dicembre |
| «pianifica c-103 e c-108 da lunedì 21 a mercoledì 23 dicembre, pochi setup e niente straordinari» | C-103 e C-108, 21–23, setup 7 e straordinari 8 |
| «Voglio pianificare la C-106 a partire da mercoledì prossimo per tre giorni» | C-106, 16–18 dicembre |

Le regole da sole non capiscono «tutte tranne…», «non includere…», «da martedì a giovedì della settimana prossima»
né «per tre giorni».

- **Tempi.** Gemma 4 ragiona prima di rispondere (circa 600–700 token di ragionamento) e i parametri per
  spegnerlo (`reasoning_effort`, `enable_thinking`) non hanno effetto con LM Studio: 30–45 secondi a richiesta. Con più
  richieste insieme si arriva a 95 s: per questo l'attesa è 180 s (`LLM_TIMEOUT`; con 60 s due richieste su sei
  ricadevano sulle regole) e i token 2000 (`LLM_MAX_TOKENS`): con 400 la risposta restava vuota. Un
  modello senza ragionamento sarebbe molto più rapido.
- L'LLM decide solo commesse, periodo e tre preferenze (straordinari, puntualità, setup); vincoli, scadenze e fermi
  li calcola sempre il backend.
- Ollama (`LLM_BASE_URL=http://localhost:11434/v1`) non è provato.

## Se qualcosa non va

| Sintomo | Causa probabile | Cosa fare |
|---|---|---|
| Il login dà errore 500, o il backend risponde ma non carica niente | MySQL fermo (Docker spento) | `./scripts/demo.sh` |
| `/health` senza `context` | servizio AI avviato senza `FLOWSYNC_CONTEXT_MODEL` | riavvialo come al punto 1 |
| La richiesta finisce in FAILED «servizio AI non raggiungibile» | servizio AI spento | avvialo; dopo molti errori il circuit breaker aspetta 30 s |
| La porta 3306 è occupata | un altro MySQL sul Mac | `DB_PORT=3307` in `code/backend/.env` |
| Piani tutti firmati ATC | dati delle prove nel database (fermi, approvazioni) | `./scripts/demo.sh --check` li segnala; `./scripts/demo.sh` ricrea il database |
