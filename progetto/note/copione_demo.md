# Copione della demo del 18 dicembre 2026

Percorso da mostrare, cosa dire a ogni passo, cosa fare se qualcosa si rompe. Lo scenario (seed V106) è spiegato in
[`scenario_demo.md`](scenario_demo.md). Aggiornato il 16 dicembre 2026, dopo la prova generale con l'LLM sulla
settimana della demo (21–25 dicembre). La versione del 10 dicembre usava la lettura a regole e i numeri della
settimana 14–18: è nella cronologia di git.

La presentazione è in inglese, quindi le frasi da dire sono in inglese. La demo arriva dopo la slide 9 («The
prototype, live»), i cui cinque passi sono i blocchi qui sotto; poi si torna alla slide 10 («M1: GO»).

## Prima della demo

1. **Il database si rifà da solo.** `./scripts/demo.sh` lo ricrea da capo a ogni avvio (dal 16 dicembre): le prove
   nel browser si possono fare liberamente, basta rilanciare lo script prima della demo. Le date di V106 partono dal
   lunedì dopo il giorno in cui il seed si applica: lanciandolo il 18 la «prossima settimana» è 21–25 dicembre.
2. **La mattina della demo:**
   - accendere OrbStack e LM Link verso il PC (`lms link status` → «connected»), con Gemma 4 12B caricato in LM
     Studio;
   - `./scripts/demo.sh --llm` (ricrea il database), poi `./scripts/demo.sh --check --llm`: deve dire «Tutto pronto»
     senza righe ATTENZIONE;
   - **durante la demo non lanciare più `./scripts/demo.sh` senza `--tieni-db`**: cancellerebbe il piano approvato.
3. **Il browser:**
   - una finestra normale con login `pianificatore`, una anonima con login `operatore` (password `demo`);
   - lingua **EN** in tutte e due, come nelle slide;
   - zoom al 125–150% (Cmd +): tutto deve leggersi dal proiettore;
   - nella finestra del pianificatore restare sulla dashboard, con la richiesta da scrivere già copiata.

## Il percorso (8–10 minuti)

### 1. La richiesta (slide 9, passo 01)

| Cosa fare | Cosa dire |
|---|---|
| **New plan**. Scrivere: «Plan orders C-101, C-102, C-103, C-105, C-106, C-107, C-108, C-109 and C-110 for next week.» → **Interpret** | "The planner writes the request as you would tell a colleague, in English or Italian. A local LLM, Gemma 4 with 12 billion parameters, reads only the intent: which orders, which period, which preferences." |
| Attesa di 20–30 s («Reading the request») | "While it reads: the prompt contains a 28-day calendar and the list of open orders, so the model chooses dates and codes instead of computing them. The answer is forced into a JSON schema and the backend checks every field; if the LLM does not answer in 20 seconds, rules take over." |
| Mostrare **Here is what I understood**: 21–25 dicembre, 9 commesse, fermo della CNC 2 martedì 22, cursori 5 / 5 / 2 | "Period, orders, and the hard constraints: due dates and the maintenance of CNC Mill 2 on Tuesday. These do not come from the LLM: the backend reads them from the database, so the model cannot invent a constraint. The sliders are the weights of the objectives; they come from the domain profile." |

Il riquadro sotto la richiesta dice ancora «Write it in Italian: for now the request reader understands Italian
only». Non è più vero (vedi «Da sapere»): se qualcuno lo nota, «that hint is out of date: since this week the
reader understands English too».

### 2. I tre piani (slide 9, passo 02)

| Cosa fare | Cosa dire |
|---|---|
| **Generate the 3 plans** | "The backend sends the same problem to the AI service three times with different weights, plus the two classic rules ATC and EDD as a benchmark. It takes less than a second." |
| Confrontare le schede e la tabella **AI versus ATC and EDD** | "Three plans, three goals. Economical is the cheapest in euros: it puts the milling on the cheaper machine, and pays for it with more late orders. Fast finishes first. Balanced follows the planner's weights: it is the recommended one, and it delays 2 orders by 14.6 hours in total. ATC delays 3 orders by 20 hours, EDD 5 orders." |

Numeri della prova generale del 16 dicembre, rifatta dopo il cambio dei piani (settimana 21–25, LLM acceso;
pesi letti: puntualità 5, straordinari 5, setup 2):

| Piano | Commesse in ritardo | Ritardo totale | Setup | Fine | Costo | Chi lo costruisce |
|---|---|---|---|---|---|---|
| Economical | 6 | 24,0 h | 12 | 3,4 giorni | **4.163 €** (il più basso) | regola EDD sulle macchine economiche |
| **Balanced** (consigliato) | **2** | **14,6 h** | 10 | 3,2 giorni | 4.304 € | policy M2 |
| Fast | 3 | 17,2 h | 9 | **2,9 giorni** (il più rapido) | 4.260 € | policy M2 |
| ATC | 3 | 20,1 h | 12 | 3,3 giorni | 4.280 € | regola |
| EDD | 5 | 15,1 h | 12 | 3,2 giorni | 4.324 € | regola |

Balanced e Fast sono identici alla prova precedente; cambia solo l'Economical, che prima era il più caro
(4.328 €) perché cercava pochi setup e non pochi euro.

### 3. Gantt e approvazione (slide 9, passo 03)

| Cosa fare | Cosa dire |
|---|---|
| Aprire il **Balanced** → Gantt, **Whole period**, poi clic su una barra | "Here is the plan on the Gantt: you can see the maintenance of CNC Mill 2 on Tuesday, and each activity with its machine and times. The plan is feasible by construction, and the backend checks it again." |
| Mostrare che la **Welder S1** ha attività (3 nel Balanced) | (serve per il passo 4: non c'è niente da dire) |
| **Approve** | "The AI proposes, the planner decides: nothing goes into execution without approval. The other two plans are marked as discarded, and the decision is in the audit log." |

### 4. Il guasto (slide 9, passo 04)

| Cosa fare | Cosa dire |
|---|---|
| Finestra dell'**operatore**: **Report a problem** → **Machine breakdown**, macchina **Welder S1**, nota «Does not switch on, maintenance called» → **Send report** | "Now the operator: on the shop floor something breaks. The report goes from the operator page, and the planner gets an alert right away." |

L'operatore non ha attività oggi, perché il piano è per la settimana dopo: il modulo funziona lo stesso e il backend
collega l'avviso al piano approvato che usa la S1.

### 5. Ripianificazione (slide 9, passo 05)

| Cosa fare | Cosa dire |
|---|---|
| Finestra del **pianificatore**: dashboard → **Alerts** → **Reschedule** | "The planner sees what the breakdown affects in the approved plan." |
| In **Until when it will stay stopped**: **lunedì 21 alle 17:00** → **Calculate the 3 new plans** | "The technician says the welder will be back on Monday at five. Rescheduling starts from now: activities already started stay where they are, the rest is recalculated." |
| Confrontare i nuovi piani e **Approve** (il Balanced) | "No new plan has late orders. Balanced and Fast need 150 minutes of setups, ATC and EDD 280 and 200; Economical costs the least. The old plan is replaced, the alert is closed, and the breakdown stays in the configuration." |

Prova del 16 (S1 ferma fino a lunedì 21 alle 17): nessun ritardo in nessun piano; setup 250 min (Economical), 150
(Balanced e Fast), 280 (ATC), 200 (EDD); costo 4.070 € l'Economical, 4.235 € il Balanced, 4.210 € gli altri.
Il 18 i numeri della ripianificazione saranno un po' diversi: parte da «adesso» e la settimana rimasta è più corta.

### 6. Chiusura (facoltativa)

| Cosa fare | Cosa dire |
|---|---|
| Pagina **AI model**: `m2-lgbm-1.0.0` attivo | "This is the model in use: the LightGBM ranker, version 1.0.0. If it were missing, the service would use ATC and then EDD." |

Poi si torna alla slide 10.

## Da non fare

- Non mettere il guasto su LASER, QC, PAINT o PRESS: non hanno macchine alternative e la ripianificazione fallisce
  («Nessun piano ammissibile»).
- Non segnalare un guasto senza fine sulla CNC 1.
- Non lasciare vuoto **Until when it will stay stopped**: con la S1 ferma fino a fine periodo i numeri non sono
  stati provati.

## Da sapere

- **Lingue mischiate.** Con l'interfaccia in inglese, i testi che costruisce il backend restano in italiano: si
  vedono in «Here is what I understood» (vincoli come «C-101 entro gio 24 dic», preferenze) e nei riassunti dei piani.
  Il frontend non manda la lingua al backend. Se qualcuno lo nota: "the interface is translated; the texts the
  backend generates are still in Italian, that is the next step."
- **Tempi dell'LLM.** Nella prova la lettura ha richiesto 21–31 s. Una richiesta più difficile funziona: «Schedule all
  open orders except C-104 from Tuesday to Thursday next week, and avoid overtime.» → C-104 esclusa, 22–24 dicembre,
  peso degli straordinari 8. Meglio non usarla in demo: cambia i numeri dei piani.

## Risposte pronte

**«Scarto dall'ottimo 43,7%»** (pagina AI model). È il confronto con il teacher CP-SAT, un risolutore esatto che
usiamo solo offline per addestrare: in media 4–6 s per istanza sui dataset sintetici, con un limite di tempo, contro
14 ms della policy. Il criterio di M1 era battere la migliore regola di dispatching, ed è passato: −11,4% di costo sul
test set, meglio della regola in 3 istanze su 4. Il 43,7% è lo spazio che resta per la rete neurale (M2) e per DAgger.

**«Perché l'Economical ha più ritardi?»** Perché guarda solo gli euro: mette ogni attività sulla macchina più
economica (la CNC 2 a 72 €/h invece della CNC 1 a 80 €/h) finché questo non la fa aspettare troppo, e non guarda le
scadenze. Il Fast guarda solo quando si finisce. Il compromesso è il Balanced, che segue i pesi del pianificatore.
Il costo è ore di lavorazione per la tariffa della macchina; i setup non costano.

**«Perché l'Economical lo fa una regola e non l'AI?»** La policy M2 è addestrata su durata, ritardo e setup e non
conosce i soldi. Il servizio AI costruisce i piani della policy e delle regole, compresa una regola che sceglie la
macchina più economica, e restituisce il migliore per l'obiettivo del piano. Insegnare il costo alla policy è un
passo successivo (nuova feature e nuovo addestramento).

**«Perché il piano ripianificato è migliore di quello di partenza?»** La ripianificazione parte da adesso, anche se
il piano approvato comincia la settimana dopo: il tempo che resta oggi diventa capacità in più. Per questo il nuovo
piano può avere meno ritardi di quello di partenza, non perché il guasto aiuti. È una scelta del backend, documentata.

**«L'LLM può inventare un vincolo?»** No. Legge solo commesse, periodo e preferenze, scegliendo da un calendario e da
un elenco messi nel prompt. Scadenze, turni e fermi li calcola il backend dal database, e scarta codici inesistenti e
periodi non sensati.

**«Usate CP-SAT in produzione?»** No: solo offline, come insegnante. In esercizio il piano lo costruisce il
dispatcher con la policy appresa; se la policy non c'è, ATC ed EDD.

## Piano B

| Cosa succede | Cosa fare |
|---|---|
| Il login dà errore, o il backend risponde ma non carica niente | Quasi sempre è MySQL fermo (OrbStack spento). `./scripts/demo.sh --llm --tieni-db` avvia OrbStack e il container senza perdere dati. |
| L'LLM non risponde | Il backend passa da solo alle regole dopo 20 s e lo scrive tra le preferenze. Si va avanti: il risultato è lo stesso. |
| Il servizio AI cade | La richiesta finisce in FAILED con «servizio AI non raggiungibile»: è il comportamento previsto, si può mostrare. Poi `./scripts/demo.sh --llm --tieni-db` lo riavvia. |
| Il frontend non si apre | `./scripts/demo.sh --llm --tieni-db` lo riavvia; in alternativa si mostra il percorso in Swagger (`http://localhost:8080/swagger-ui.html`). |
| I numeri non sono quelli attesi | Probabilmente lo script è stato lanciato con `--tieni-db` e il DB contiene prove precedenti: `./scripts/demo.sh --check --llm` lo dice. Si va avanti e si spiega cosa si vede: il confronto con ATC ed EDD resta. |
| La ripianificazione fallisce | Risorsa senza alternative o guasto senza fine: il messaggio lo spiega e l'avviso torna aperto. Ripetere con la S1 e una fine. |

I log dei servizi avviati da `scripts/demo.sh` sono in `$TMPDIR/flowsync-demo/`.
