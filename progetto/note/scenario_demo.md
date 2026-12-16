# Scenario della demo del 18 dicembre: come è stato costruito e come rifarlo

Guida passo per passo a come è nato il seed `V106__demo_scenario.sql` (8 dicembre 2026), scritta per poterlo
rifare o cambiare da soli. Per ogni passo: cosa si fa, perché, dove guardare, che comandi usare.

Il risultato atteso è in fondo a [Passo 7](#passo-7-verificare-da-capo-a-fondo). I punti aperti dopo la prova nel
frontend sono in [Limiti e punti aperti](#limiti-e-punti-aperti).

## Il problema di partenza

Con le sole commesse C-101…C-104 del seed V102 i tre piani (Economico, Bilanciato, Veloce) e le due regole (ATC,
EDD) davano **lo stesso Gantt**: in demo non c'era niente da confrontare. Serviva uno scenario in cui:

1. le varianti siano diverse tra loro;
2. il piano consigliato (Bilanciato) sia visibilmente migliore di ATC ed EDD;
3. ogni piano sia firmato dalla policy (`solver = POLICY`), non da una regola;
4. tutto questo con i cursori che il pianificatore vede davvero, senza toccarli.

L'idea chiave: **non si indovina a mano**. Si costruisce in Python la stessa ProblemSpec che costruirebbe il
backend, si chiama la stessa funzione del servizio AI e si cercano, al computer, scadenze e durate che danno un
bel confronto. Solo alla fine si scrive il seed.

---

## Passo 1. Guardare cosa riceve davvero l'AI

Il backend salva in `planning_request.problem_spec` la ProblemSpec esatta che manda al servizio AI. È il modello da
imitare: leggerla toglie ogni dubbio su formati, unità e nomi.

```bash
cd code/backend
docker exec -it flowsync-mysql mysql -uflowsync -p flowsync
```

La password è `DB_PASSWORD` del `.env`. Poi:

```sql
SELECT id, label, created_at FROM planning_request;
SELECT JSON_PRETTY(problem_spec) FROM planning_request WHERE id = 1\G
```

Cosa notare nella spec:

- `horizon.length_min`: i minuti sono **minuti lavorativi**, non di calendario. Con i turni 8–12 e 13–17 un giorno
  vale 480 minuti, lunedì–venerdì 2400.
- `jobs[].due_min`: la scadenza convertita in minuti lavorativi.
- `activities[].modes`: una voce per ogni risorsa ammessa, ognuna con la sua durata.
- `setup_times`: coppie di **attività**, non di famiglie (vedi Passo 2).
- `resources[].availability`: intervalli liberi; il fermo di una macchina è un buco tra due intervalli.

## Passo 2. Leggere come il backend costruisce la spec

Tutto in `code/backend/src/main/java/it/unicam/flowsync/planning/service/`:

| File | Cosa ci si impara |
|---|---|
| `PlanningContextFactory.java` | Quali dati legge dal DB: commesse, attività, risorse, turni, fermi, setup |
| `PlanningContext.java` (`problemSpec`) | Come li trasforma: date → minuti lavorativi, setup per famiglia → per coppia di attività |
| `PlanAssembler.java` (`objectiveWeights`) | Come i cursori diventano i pesi delle tre varianti |
| `InterpretService.java` | Come il testo della richiesta diventa commesse, periodo e cursori |
| `PlanKpis.java` | Come si calcolano i numeri delle schede (ritardo, setup, costo in €) |

Le regole da tenere a mente:

**Scadenze.** Ora di Roma, poi minuti lavorativi dall'inizio del periodo. Per il giorno `d` (0 = lunedì):

| Scadenza (Roma) | In UTC nel DB | Minuto |
|---|---|---|
| 12:00 | 11:00 | `d·480 + 240` |
| 16:00 | 15:00 | `d·480 + 420` |

**Setup.** Nel DB stanno per famiglia, per esempio PAINT RAL7035↔RAL9005 30 min e LASER/CNC1/CNC2 ACCIAIO↔INOX
20 min. Nella spec diventano una riga per ogni coppia di attività delle due famiglie che possono andare su quella
risorsa.

**Pesi delle varianti** (`objectiveWeights`). Con p = puntualità e s = setup, dai cursori:

| Variante | makespan | weighted_tardiness | setup |
|---|---|---|---|
| BALANCED | 2 | p | s |
| FAST | 7 | max(p,1)/2 | 1 |
| ECONOMIC | 1 | max(p,1)/2 | 7 |

Ogni riga è poi normalizzata a somma 1. ATC ed EDD si calcolano con i pesi di BALANCED.

**Cursori iniziali.** Non sono 5/5: li decide `InterpretService`.

- Il profilo FACTORY dà puntualità 5 e setup 2.
- Parole come "puntual", "in tempo", "scadenz", "ritard", "urgent" portano la puntualità a 9.
- Parole come "setup", "cambi", "attrezzaggi" portano il setup a 7.

> Errore da non ripetere: all'inizio avevo assunto 5/5, e ho dovuto rifare le verifiche con 5/2. **Prima di
> progettare, leggi i valori veri dal codice o da una richiesta salvata** (`objective_weights` di
> `planning_request`).

## Passo 3. Progettare in Python, non nel DB

Provare uno scenario nel DB vuol dire: scrivere SQL, ricreare il DB, riavviare il backend, fare la richiesta.
Diversi minuti per tentativo. In Python, con la stessa funzione del servizio, ci vuole meno di un secondo.

Lo script (da lanciare con il venv di `code/ai`) fa due cose:

- `build_spec(...)` costruisce la ProblemSpec come il Passo 2;
- `evaluate(...)` chiama `service.solve` per le tre varianti e per ATC ed EDD e stampa i KPI.

Il nucleo:

```python
import sys
from pathlib import Path
AI = Path("code/ai").resolve()
sys.path.insert(0, str(AI))
from dispatcher import service, objective
from dispatcher.service import ProblemSpec, to_instance

POLICY = AI.parent.parent / "dati/modelli/pubblicati/m2-lgbm-1.0.0"
service.set_policy(service.load_policy(POLICY))       # come FLOWSYNC_POLICY_MODEL nel servizio

def evaluate(spec_for):                               # spec_for(pesi, solver) -> dict della ProblemSpec
    out = {}
    for name, w in VARIANTS.items():                  # i pesi calcolati come objectiveWeights
        out[name] = service.solve(ProblemSpec.model_validate(spec_for(w, None)))
    for rule in ("ATC", "EDD"):                       # le regole, con i pesi di BALANCED
        out[rule] = service.solve(ProblemSpec.model_validate(spec_for(VARIANTS["BALANCED"], rule)))
    for name, r in out.items():
        k = r.kpis
        print(name, r.solver, k.makespan_min, k.weighted_tardiness, k.late_jobs, k.total_setup_min)
    return out
```

Due dettagli da sapere:

- Il solver si forza con `options.solver = "ATC"` o `"EDD"`. Senza, risponde il portafoglio: il piano più
  economico tra la policy e le regole (decisione P5).
- Due piani sono "uguali" se hanno le stesse assegnazioni. Una firma comoda è
  `tuple(sorted((a.activity_id, a.resource_ids[0], a.start_min) for a in r.assignments))`.

## Passo 4. Cercare lo scenario

Si parte da uno scenario plausibile scritto a mano: sei commesse nuove, con acciaio e inox su laser e frese e due
colori in verniciatura, così i setup contano. Poi si lascia lavorare il computer.

**Ricerca casuale.** Si estraggono a caso le scadenze (giorno 0–4, ore 12 o 16) e un fattore sulle durate, e si
dà un punteggio a ogni tentativo:

- quante varianti sono distinte (più sono meglio);
- se tutte e tre sono della policy;
- se il Bilanciato non è peggiore di ATC ed EDD su ritardo pesato, setup, commesse in ritardo e fine lavori.

**Ricerca locale** attorno ai candidati migliori. Si cambia una cosa alla volta (una scadenza di un giorno, o la
durata di un'attività del ±10–30%) e si tiene la modifica solo se il punteggio non peggiora. Le durate di
C-101…C-103 restano ferme: sono commesse già nel seed e non si toccano.

**Scarti fatti a mano**, guardando i risultati:

- i candidati in cui una variante la vince una regola, perché il frontend la mostrerebbe come "Regola ATC
  (riserva)";
- i candidati che reggono solo con cursori diversi da quelli iniziali.

**Prova di robustezza.** Lo scenario scelto si riprova:

- con setup 2 e con setup 7;
- con 4 giorni lavorativi invece di 5 (la settimana di Natale).

Così non si rompe se il pianificatore muove un cursore o se cambia la settimana.

## Passo 5. Controllare cosa vedrà il pubblico

Un buon risultato nei numeri non basta: conta come appare sullo schermo.

- **Etichette.** `code/frontend/src/lib/labels.ts` chiama "riserva" ogni piano con `solver` ATC o EDD, anche
  quando lo stato è OK.
- **Tabella di confronto** (`BaselineComparison`). Mostra solo il ritardo **non pesato**. Il vantaggio della policy
  (fa ritardare solo le commesse a priorità bassa) si vede nelle schede dei piani e nel Gantt, non lì.
- **Testo della richiesta.** Non deve parlare di scadenze o ritardi: la puntualità salirebbe a 9 e i tre piani
  diventerebbero uguali.

## Passo 6. Scrivere il seed

Le regole di Flyway del progetto (vedi `CLAUDE.md`):

- **un file nuovo**, mai modificare uno già applicato;
- i seed di sviluppo da V100 in su, in `src/main/resources/db/seed/`;
- applicati solo con il profilo `dev` e nei test.

Struttura di `V106__demo_scenario.sql`:

1. **Commento in testa** con i risultati misurati. Chi lo apre sa subito cosa aspettarsi.
2. **`@mon`**, il lunedì successivo al giorno in cui il seed si applica. Tutte le date sono relative a lui, così lo
   scenario cade sempre nella "prossima settimana".
3. **`UPDATE`** delle scadenze di C-101…C-103 e del fermo della CNC2 del seed V104. Per il fermo:
   `planning_request_id IS NULL`, così non si toccano i fermi creati dalle ripianificazioni.
4. **`INSERT`** delle commesse C-105…C-110 (READY, profilo FACTORY), poi delle loro attività, dei modi (risorse e
   durate) e delle precedenze (catene lineari). Sempre con `INSERT … SELECT … JOIN` sui codici, mai con id
   scritti a mano.
5. **Riga del modello.** Prima si ritira (`RETIRED`) ogni altra policy `ACTIVE`, poi si inserisce
   `m2-lgbm-1.0.0` come `ACTIVE`, con le metriche del banco di valutazione (E9) in `JSON_OBJECT`.

Le date nel DB sono in **UTC**: 16:00 a Roma = 15:00 UTC (in inverno).

## Passo 7. Verificare da capo a fondo

**1. Avviare servizio AI e backend** (due terminali):

```bash
cd code/ai
FLOWSYNC_POLICY_MODEL=../../dati/modelli/pubblicati/m2-lgbm-1.0.0 .venv/bin/python -m uvicorn dispatcher.service:app --port 8000
```

```bash
cd code/backend
mvn spring-boot:run -Pdev
```

All'avvio Flyway applica V106 sul DB esistente: nel log c'è "Migrating schema … to version 106".

**2. Fare la richiesta via API**, come fa il frontend:

- `POST /auth/login` come `pianificatore`;
- `POST /plan-requests/interpret` con il testo;
- `POST /plan-requests` con commesse, periodo e pesi restituiti dall'interpretazione;
- `GET /plan-requests/{id}` ogni secondo, finché lo stato è `COMPLETED`.

Lo script usato stava nello scratchpad, quindi non è nel progetto; sono 25 righe di `urllib`. Swagger
(`http://localhost:8080/swagger-ui.html`) fa la stessa cosa a mano.

**3. Lanciare i test del backend.** Su un DB nuovo (Testcontainers) dimostrano che V106 si applica anche da zero:

```bash
mvn test > target/mvn-test.log 2>&1
```

L'8 dicembre: 93 test, tutti verdi.

**Risultato atteso** (richiesta REQ-0002, cursori 5/5/2, fine dei lavori al minuto 1440 per tutti):

| Piano | Solver | In ritardo | Ritardo pesato | Setup | Costo |
|---|---|---|---|---|---|
| Economico | POLICY | 2 (C-108, C-110) | 1115 | 150 min | 4.274 € |
| Bilanciato = Veloce | POLICY | 2 (C-108, C-110) | 875 | 210 min | 4.250 € |
| ATC | regola | 3 (anche C-107) | 960 | 250 min | 4.270 € |
| EDD | regola | 5 (anche C-105, C-106) | 1875 | 230 min | 4.270 € |

## Passo 8. Provare nel frontend (la prova generale)

Con servizio AI e backend accesi (Passo 7), nel terzo terminale:

```bash
cd code/frontend
npm install
```

```bash
VITE_USE_MOCKS=false npm run dev
```

Note sull'avvio:

- `npm install` serve la prima volta, o dopo che cambiano le dipendenze. Senza, `vite: command not found`.
- `VITE_USE_MOCKS=false` manda tutto al backend vero e non avvia MSW. Con `VITE_REAL_AREAS=all` MSW parte
  comunque, e nel browser integrato di Claude il service worker non si registra: la pagina resta bianca.

Il percorso da provare, su `http://localhost:5173`, come `pianificatore` / `demo`:

1. **Nuova pianificazione**, con il testo «Pianifica le commesse C-101, C-102, C-103, C-105, C-106, C-107, C-108,
   C-109 e C-110 per la prossima settimana.» Poi **Interpreta**.
2. Controllare il periodo (lunedì–venerdì), le 9 commesse, il fermo della CNC2 di martedì, i cursori 5 / 5 / 2.
3. **Genera i 3 piani**: le schede devono riportare i numeri della tabella del Passo 7.
4. **Apri nel Gantt** il Bilanciato, poi **Tutto il periodo**: si vede il fermo della CNC2, e cliccando una barra
   il dettaglio.
5. Pagina **Modello AI**: `m2-lgbm-1.0.0` attivo.

**Prima della demo** (settimana del 14 dicembre) il DB va ricreato, perché le date partono dal lunedì successivo al
giorno in cui il seed si applica. Con il backend fermo:

```bash
cd code/backend && docker compose down -v
```

Al successivo `mvn spring-boot:run -Pdev` Flyway riparte da zero e applica tutti i seed. Attenzione: `down -v`
**cancella tutti i dati** del DB di sviluppo, comprese le richieste e i piani di prova.

Dal 16 dicembre lo fa `./scripts/demo.sh` a ogni avvio (con `--tieni-db` no): non serve più ricrearlo a mano.

## Passo 9. Documentare

- `code/backend/CHANGELOG.md`: cosa, quando, impatto sulla tesi.
- `code/backend/README.md`: tabella dei seed e paragrafo "Scenario della demo".
- `teoria/Tesi/CRONOLOGIA.md`: una voce datata con i capitoli da toccare.

---

## Limiti e punti aperti

Visti nella prova nel frontend dell'8 dicembre, dal più grave:

1. ~~**CP-SAT nella pagina Modello AI.**~~ Risolto il 9 dicembre: la pagina non mostra più CP-SAT come riserva né
   la soglia del 60%, e `/models/status` non ha più `cpSatAvailable` e `confidenceThreshold`.
2. **"Scarto dall'ottimo 43,7%"** è il primo numero della pagina Modello AI. Serve una risposta pronta, oppure
   mettere in evidenza il −11,4% rispetto alla migliore regola (criterio di M1).
3. **L'Economico costa più del Bilanciato** (4.274 € contro 4.250 €) pur avendo l'etichetta "più economico". Il
   costo in € di `PlanKpis` conta solo le ore di lavorazione per la tariffa oraria: niente setup, niente ritardo.
4. **Bilanciato e Veloce coincidono**: la policy reagisce poco ai pesi (E10). In demo i piani diversi sono due.
5. **Tabella di confronto**: sul ritardo non pesato ATC sembra meglio (14 h contro 14 h 35).
6. **Frontend** (Mattia):
   - le scadenze sono elencate come "Vincoli rigidi", ma due commesse finiscono in ritardo;
   - nel Gantt i colori si ripetono (C-102, C-107 e C-108 sono tutte blu).

## Se devi cambiare lo scenario

1. Cambia i dati nello script Python (Passo 3), non nel SQL.
2. Riprova con cursori 5/2 e 5/7 e con 4 e 5 giorni (Passo 4).
3. Guarda solver ed etichette come li vedrà il pubblico (Passo 5).
4. Scrivi un **nuovo** seed (V107, …): V106 è già applicato sui DB di sviluppo e non si modifica.
5. Ripeti Passo 7 e Passo 8, poi Passo 9.

## Lista per Mattia (frontend)

Raccolta il 10 dicembre 2026 provando il percorso della demo via API, con approvazione e ripianificazione. In ordine
di importanza per la demo:

1. **Baseline senza piano.** Dopo un guasto EDD (o ATC) può non trovare un piano. Fino al 10 dicembre il backend la
   mandava con `kpis: null`, e `BaselineComparison` legge `r.kpis.totalTardinessMin`: la pagina dei piani sarebbe andata in
   errore. Dal 10 dicembre il backend non la manda più (contratto A.4): `baselines` può avere un solo elemento o
   nessuno. Da controllare che la tabella regga con una sola regola.
2. **Piani firmati da una regola.** Quando il portafoglio sceglie ATC per tutte e tre le varianti (successo in una
   ripianificazione con il laser fermo), le schede dicono «Regola ATC (riserva)» tre volte. Valutare un'etichetta
   come «Regola ATC: più economica della policy su questi dati». Oggi il motivo non arriva al frontend: se serve, va aggiunto al contratto (backend).
3. **Scadenze come «Vincoli rigidi»** nell'interpretazione, ma due commesse finiscono in ritardo (già nei punti
   aperti).
4. **Colori del Gantt** che si ripetono (C-102, C-107 e C-108 blu, già nei punti aperti).
5. **Testo senza commesse.** Dal 10 dicembre l'interpretazione aggiunge tra le `preferences` «Nessuna commessa
   nominata nella richiesta: propongo tutte quelle aperte (N)». Nessuna modifica necessaria: il frontend le mostra
   già. Il frontend non eredita commesse dalla richiesta precedente (controllato: `key={result.n}`).
6. **Fermi su più giorni** nei vincoli: dal 10 dicembre il testo riporta anche il giorno di fine («gio 10 dic,
   17:41 – ven 18 dic, 17:00»). Nessuna modifica necessaria.
7. **«confidenza 0%» sulla stima di M1.** Nel pannello dell'attività selezionata la stima di M1 si legge «2 h 12
   (56 min – 6 h 55, confidenza 0%)», ma il backend manda `estimate.confidence: null` (M1 dà un intervallo, non una
   confidenza). Con `null` la confidenza non va mostrata. Visto nel browser il 10 dicembre (REQ-0002, C-101/V).

**Con M1 caricato i numeri cambiano** (10 dicembre, DB ricreato, REQ-0002): M1 stima la verniciatura di C-101 in
132 minuti (intervallo 56–415) invece dei 60 di default. I tre piani sono ora tutti diversi e tutti della policy:
Economico 2 in ritardo, 4.328 €; Bilanciato 2 in ritardo (14 h 35), 4.304 €; Veloce 3 in ritardo, 4.260 €; ATC 20 h
07 di ritardo, 4.280 €; EDD 15 h 05, 4.324 €. La tabella del Passo 7 vale solo senza M1.
