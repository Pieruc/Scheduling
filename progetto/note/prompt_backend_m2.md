# Prompt: finire backend e M2

Sono Alessio: in FlowSync sono miei il backend e la policy M2. Porta avanti queste due parti seguendo le fasi qui
sotto, nell'ordine, fino a dove riesci. Le regole del progetto sono nel `CLAUDE.md` della cartella sopra: valgono
tutte, qui ripeto solo quelle che si sbagliano più facilmente.

## Come lavorare

- Vai avanti da solo da un passo all'altro. Fermati solo per le voci segnate **[CHIEDI]**; se una è bloccata,
  passa a un passo che non dipende da lei e fammi le domande tutte insieme.
- Un passo è finito quando il suo **Fatto quando** è verificato. Allora spunta la casella in questo file e scrivi
  accanto data e risultato: così una sessione nuova riparte da qui.
- Prima di scrivere codice controlla che questo file sia ancora vero: il repo cambia anche per mano degli altri.
- Riporta i risultati come sono. Se la GNN non batte il pilota, è un risultato valido: si scrive e resta il pilota.
- **Niente commit né push** finché non li chiedo. A fine fase proponi i commit divisi per area.
- **File di altri:** `code/ai/dispatcher/`, `code/ai/m1/` e `code/ai/m2/teacher.py` sono di Leonardo,
  `code/frontend/` è di Mattia. Se ti serve cambiarli: **[CHIEDI]**.
- **CP-SAT solo offline**, mai come motore o riserva in esercizio. La *shadow mode* è stata tolta: non rifarla.
- **Flyway:** non toccare migrazioni e seed già applicati. I prossimi liberi sono V12 e V107 (ricontrolla).
- Non cancellare file o dati e non ricreare il database (`docker compose down -v`): lo faccio io.

## Scadenze

| Data | Cosa |
|---|---|
| 18 dicembre 2026 | Milestone M1 **con demo**: usa il pilota LightGBM `m2-lgbm-1.0.0`, non la GNN |
| 23 dicembre 2026 | Milestone M2: sistema minimo da capo a fondo |
| 29 gennaio 2027 | Milestone M3: feature freeze, verdetto sulla GNN |
| 10 febbraio 2027 | Milestone M4: consegna |

Fino al 18 dicembre non cambiare niente che possa rompere la demo: il modello caricato dal servizio resta
`m2-lgbm-1.0.0`.

## Da leggere prima

- `CONTRATTI_API.md` (A.4–A.7, B, C): formati, v1.2.
- `code/backend/README.md` e le prime voci di `code/backend/CHANGELOG.md`.
- `code/ai/docs/decisioni.md` (S, V, P, K1, T6, X12) e `code/ai/docs/esperimenti.md` (E7–E10).
- `progetto/note/scenario_demo.md`: lo scenario della demo e i suoi punti aperti.
- `progetto/note/guida_policy_neurale_m2.md`: il progetto della GNN (§4–§8, §10, §12). Leggila per la fase 3.

---

## Fase 0. Punto di partenza

- [x] `git status` e `git log`. Il 10 dicembre erano da committare solo la correzione del `lower_bound` in
  `m2/teacher.py` con le note in `decisioni.md` e `CRONOLOGIA.md`, più questo file. Non annullarle.
  *10/12: confermato, nessuna altra modifica da committare.*
- [x] Test verdi, con i conteggi annotati qui: AI (`cd code/ai && .venv/bin/python -m pytest -q`) e backend
  (`cd code/backend && mvn test > target/mvn-test.log 2>&1`). I test del backend vogliono Docker: se è spento,
  `open -a OrbStack`.
  *10/12: AI 159 passati, 9 saltati; backend 93 verdi (98 dopo le correzioni della fase 1, 105 dopo FR-28 e circuit
  breaker). OrbStack era spento e il container `flowsync-mysql` fermo: riavviato con `docker start`, senza ricreare
  niente (il backend su 8080 rispondeva 401 ma il login dava 500).*
- [x] Servizi su. Guarda prima se le porte 8000, 8080 e 5173 rispondono già; altrimenti, in background:

  ```bash
  cd code/ai && FLOWSYNC_POLICY_MODEL=../../dati/modelli/pubblicati/m2-lgbm-1.0.0 .venv/bin/python -m uvicorn dispatcher.service:app --port 8000
  cd code/backend && mvn -q spring-boot:run -Pdev
  cd code/frontend && VITE_USE_MOCKS=false npm run dev -- --port 5173 --strictPort
  ```

**Fatto quando:** tutti i test passano e `GET :8000/health` elenca `m2-lgbm-1.0.0`.
*10/12: fatto. I tre servizi erano già su (non avviati in questa sessione); `/health` elenca `m2-lgbm-1.0.0`.*

## Fase 1. La demo (entro il 17 dicembre)

- [x] **Approvazione e ripianificazione da capo a fondo.** Non sono mai state provate sullo scenario della demo.
  Prova richiesta → tre piani → approvazione → segnalazione di un guasto → ripianificazione → approvazione del
  nuovo piano, via API (login `pianificatore` / `demo`) e nel browser se ne hai uno; se no, scrivimi i clic da fare.
  Correggi i difetti del backend.
  *10/12: via API funziona (`scripts/demo_e2e.py`): piano vecchio SUPERSEDED, nuovo APPROVED, avviso chiuso, nessuna barra
  sulla risorsa ferma; su fallimento fermo cancellato e avviso riaperto. Corretto: baseline con `kpis: null` (la
  tabella del frontend sarebbe andata in errore). Da sapere: guasto senza fine su LASER/QC/PAINT/PRESS = nessun piano;
  la ripianificazione parte da adesso e può anticipare il lavoro (scelta documentata). Nel browser non provato:
  i clic sono nel copione. **Il DB di sviluppo ora contiene fermi e approvazioni delle prove** (CNC1 fino al 18/12,
  LASER e WELD1 fino al 14/12): va ricreato prima della demo.*
- [x] **Richiesta senza commesse che eredita quelle della precedente.** Trova prima se nasce in `InterpretService`
  o nel frontend. Nel backend: correggi, con un test. Nel frontend: mettilo nella lista per Mattia.
  *10/12: nessuno dei due eredita. Senza codici il backend propone tutte le commesse aperte, che sullo scenario sono
  le stesse della richiesta precedente: ora lo dice in `preferences` (test in `PlanningApiTest`). Corretto anche il
  testo dei fermi su più giorni (`InterpretSpanTest`).*
- [ ] **Economico che costa più del Bilanciato** (4.274 € contro 4.250 €): il costo di `PlanKpis` non conta i
  setup. **[CHIEDI]** proponendo le alternative, per esempio setup nel costo o etichetta diversa.
  *10/12: misurato. Con i minuti di setup a tariffa oraria l'ordine si inverte: Economico 4.414 €, Bilanciato 4.435 €,
  ATC 4.523 €, EDD 4.502 €. Domanda aperta, nessuna modifica.*
- [ ] **Bilanciato e Veloce uguali.** Capisci perché (`PlanAssembler.objectiveWeights`, il portafoglio, la policy
  che reagisce poco ai pesi: E10). **[CHIEDI]** con le opzioni; non ritoccare i dati solo per far bella figura.
  *10/12: causa trovata. Sullo scenario tutti i piani candidati finiscono al minuto 1440, quindi il peso del
  makespan (il tratto del Veloce) non sceglie niente e lo stesso piano vince per i pesi di BALANCED e di FAST; misurato
  con il cursore dei setup a 2, 5 e 7 (sempre uguali). Con setup = 2 i due hanno anche lo stesso rapporto
  ritardo:setup, ma non è la causa. Non è (solo) E10. Domanda aperta, nessuna modifica.*
- [x] **`scripts/demo.sh`**: avvia i tre servizi, aspetta che rispondano, dice se il DB va ricreato. Le date di V106
  partono dal lunedì dopo la creazione del DB: per la demo va ricreato tra il 14 e il 17 dicembre, da me.
  *10/12: `scripts/demo.sh` (e `--check`) nella radice. Provato con i servizi già accesi; i rami che avviano i servizi non
  sono stati provati, perché i servizi non li ho avviati io e non li ho fermati.*
- [x] **Copione** in `progetto/note/copione_demo.md`: passi, cosa dire, piano B se un servizio cade, risposte
  pronte sul «43,7% rispetto al teacher» e sul ritardo non pesato, dove ATC sembra migliore.
- [x] **Lista per Mattia** in fondo a `scenario_demo.md`. *10/12.*

**Fatto quando:** il percorso intero riesce due volte di fila partendo da `scripts/demo.sh`.
*10/12, ore 18: backend riavviato con il codice nuovo tramite `./scripts/demo.sh` (ha riavviato anche MySQL, che Spring
 ferma quando il backend si spegne). `scripts/demo_e2e.py` riesce due volte di fila (REQ-0009/0010 e REQ-0011/0012): piano
 vecchio SUPERSEDED, nuovo APPROVED, avviso chiuso, nessuna barra sulla S1 ferma, EDD senza piano non più restituita.
 I numeri non valgono (tutti i piani ATC, 7 in ritardo) perché il DB contiene i fermi delle prove. Resta da fare sul
 DB ricreato: Passo 7 con i numeri attesi e la prova nel browser.*

## Fase 2. Il backend (entro il 23 dicembre)

Prima del 18 dicembre ogni modifica al backend è finita solo se il percorso della demo funziona ancora (Passo 7 di
`scenario_demo.md`, più approvazione e ripianificazione). Se lo rompe, si rimanda a dopo il 18.

- [ ] **Durate stimate da M1 (FR-28).** *10/12: punti 2 e 3 fatti, punto 1 fatto per `activity_type`; manca la
  quantità (domanda aperta) e la prova con il modello M1 vero. Aperto, dopo il 18/12: il backend salva la stima di M1
  solo per il modo scelto dal piano; per gli altri modi senza durata le `durations` del Gantt e il controllo di
  MODIFY usano ancora la durata della barra o la media, non la stima di M1. Va salvata la stima per ogni modo.* Dal 10 dicembre il servizio stima le durate nulle (X12), ma il backend
  non lo sfrutta. Oggi una durata mancante su tutti i modi arriva già nulla nella ProblemSpec; mancano:
  1. `activities[].features` con `activity_type` (il nome dell'attività) e `quantity`. La quantità non esiste nel
     database: servirebbe una V12 e un campo nel contratto A. **[CHIEDI]**; intanto fai `activity_type`;
  2. la lettura di `context_adjustments`, oggi ignorato, per salvare stima e incertezza e renderle visibili
     nell'API (Gantt o dettaglio del piano). Le versioni dei modelli si salvano già, unite in una sola stringa;
  3. i test, con il server AI finto di `PlanningApiTest`.

  Il modello M1 pubblicato non è su questo computer (`dati/` è fuori da git): per la prova vera va chiesto a
  Leonardo. Controlla anche che piani, baseline e durate mostrate usino la stessa stima.
- [x] **Circuit breaker** (contratto B.4): Resilience4j in `AiClient`, apre al 50% di errori su 20 chiamate,
  riprova dopo 30 s; attesa di 500 ms tra i tentativi e, come da contratto, nuovo tentativo solo su 503 e timeout
  (oggi su tutti i 5xx). Test per circuito aperto e richiuso.
  *10/12: codice e test fatti (`AiClientTest`, 5 test; `mvn test` 105 verdi). Percorso della demo riuscito due volte col
  backend nuovo (10/12, ore 18), sul DB ancora da ricreare.*
- [ ] **Confronto contratto–codice**: ogni endpoint e campo di A.1–A.7 contro i controller e i DTO. Correggi il
  backend dove sbaglia; dove è il contratto a essere vecchio aggiornalo e dimmi chi avvisare.
- [ ] **[CHIEDI]** quali fare tra: termine degli straordinari nell'obiettivo (lo slider oggi non ha effetto),
  `scope` della ripianificazione (salvato ma senza effetto), limite ai tentativi di login, revoca dei refresh
  token, eventi CloudEvents (attività 20 del Gantt, non iniziata), Docker Compose di tutto il sistema (attività 28,
  da fare con gli altri).

**Fatto quando:** `mvn test` è verde e una commessa con una durata mancante dà un piano con la stima visibile via
API (col server finto, se manca il modello M1).

## Fase 3. M2: la rete neurale (verdetto entro il 29 gennaio)

Puoi iniziare 4a e 4b appena la fase 1 è chiusa o bloccata. I criteri vanno scritti **prima** dei risultati.

Vincoli validi per tutti i passi:

- **Memoria:** il computer è un Apple M1 con 8 GB. I grafi si leggono dal disco a blocchi, non tutti insieme.
  PyTorch e PyTorch Geometric sono già nel venv. Addestramenti lunghi in background, con log e checkpoint.
- **Una sola funzione per lo stato**, usata in training e in esercizio. I nodi modo riusano le 23 feature di
  `m2/features.py`: non ricalcolarle altrove.
- **`dispatcher` non importa `m2`** (K1): la GNN si carica dal `loader` scritto in `meta.json`.
- **Val per scegliere, test una volta sola**, al verdetto (V4). Si sceglie sul costo dei piani, non sulla loss.
- Semi fissi. Versioni nuove in cartelle nuove sotto `dati/`, mai sopra quelle esistenti.

Passi:

- [ ] **4a. Stato come grafo.** `build_state(dispatcher, candidati, ctx) -> HeteroData`, con nodi attività, modo e
  risorsa, gli archi e i pesi dell'obiettivo (guida §4.3). **Fatto quando:** i test lo confrontano col dispatcher
  su istanze piccole scritte a mano.
- [ ] **4b. Dataset di grafi** in `dati/graphs/v1/`, rigiocando il teacher. Separa in `m2/dataset.py` il giro sui
  passi dalla scrittura del CSV, così CSV e grafi lo condividono (il codice è di Leonardo: va avvisato). **Fatto quando:** passi, etichette e split
  coincidono con il dataset v1 (train 16.198, val 3.472, test 2.705 passi).
- [ ] **4c. Modello e training** (guida §5–§7). Prima prova: imparare a memoria un batch. **Fatto quando:** la
  top-1 su val supera il pilota (51,5–52,4%); se non ci arriva, scrivi la diagnosi prima di andare avanti.
- [ ] **4d. Scelta su val** con `m2.evaluate`, che oggi con `--model` carica solo LightGBM e va esteso: GNN e pilota, da soli e con `--portfolio`, con le ablazioni (senza
  precedenze, senza pesi dell'obiettivo, 1–3 strati). Riferimento su val: pilota −11,9% rispetto alla migliore
  regola, −19,9% col portafoglio. Guarda anche se i tre piani diventano più diversi (`--variants`).
- [ ] **4e. DAgger.** Serve CP-SAT con le mosse già fatte bloccate, quindi una modifica a `m2/teacher.py`:
  **[CHIEDI]**. Misura prima il costo su 10 istanze e dimmi la stima del totale. 2–3 iterazioni.
- [ ] **4f. In esercizio.** `m2/gnn_serving.py` con `load_policy`, sul modello di `m2/serving.py`: una `Rule` per
  richiesta, accesso protetto al modello, controllo dello schema al caricamento. Pubblica una versione nuova con il
  record del contratto C. **Fatto quando:** il servizio la carica, una richiesta completa del backend riesce e il
  tempo per piano sta ben sotto i 5 s.
- [ ] **5. Verdetto.** Scrivi il criterio in `decisioni.md` e **[CHIEDI]** la conferma; poi test, una volta:
  GNN, pilota, regole, teacher, con intervallo bootstrap. Generalizzazione su istanze più grandi, benchmark
  (Brandimarte, JSPLIB) e profilo diverso. La GNN sostituisce il pilota solo se lo batte.

## Dopo ogni passo

- Backend: `CHANGELOG.md`, e `README.md` se cambia il comportamento. Contratto, se cambia un formato.
- M2: scelte in `decisioni.md`, misure in `esperimenti.md`, con data e comandi per rifarle.
- `teoria/Tesi/CRONOLOGIA.md`: una voce, con i capitoli da toccare.
- A fine fase, la tesi (in inglese, solo fatti verificati): backend in `later/06_implementation`, M2 in
  `later/05_ai_module` e `later/07_evaluation`. Aggiorna `\statusdate` solo dopo aver ricontrollato tutti i
  riquadri, perché la data è unica.

A fine fase dimmi: cosa è fatto e come l'hai verificato, cosa no, le domande, chi avvisare e di cosa.

Comincia dalla fase 0.
