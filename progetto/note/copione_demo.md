# Copione della demo del 18 dicembre 2026

Percorso da mostrare, cosa dire a ogni passo, cosa fare se qualcosa si rompe. Lo scenario (seed V106) e i numeri
attesi sono spiegati in [`scenario_demo.md`](scenario_demo.md). Scritto il 10 dicembre 2026.

## Prima della demo (tra il 14 e il 17 dicembre)

1. **Ricreare il database** (lo fa Alessio): le date di V106 partono dal lunedì dopo il giorno in cui il seed si
   applica. Con il backend fermo: `cd code/backend && docker compose down -v`. Poi `./scripts/demo.sh`, che lo riavvia e
   riapplica i seed.
2. `./scripts/demo.sh --check` deve dire «Tutto pronto» e **nessuna** riga ATTENZIONE: fermi creati da ripianificazioni o
   piani già approvati cambiano i numeri della demo.
3. **Prova generale** del Passo 7 e del Passo 8 di `scenario_demo.md`. **Tutti i numeri di questo copione vanno
   rimisurati sul DB ricreato**: sono della settimana 14–18 dicembre, mentre quella della demo (21–25 dicembre) ha 4
   giorni lavorativi, perché il 25 e il 26 sono festivi nel calendario. La prova di robustezza dello scenario con 4
   giorni è nel Passo 4 di `scenario_demo.md`, ma i valori esatti cambiano. Si aggiornano i numeri di questo
   copione, non i dati.
4. Prova della ripianificazione: `python3 scripts/demo_e2e.py` fa tutto il giro via API. **Scrive nel DB** (approva piani e
   lascia il fermo): dopo la prova il DB va ricreato di nuovo. Meglio provarla nel browser e ricreare il DB una
   volta sola, alla fine.
5. La mattina della demo: `./scripts/demo.sh`, poi login in una finestra del browser come `pianificatore` e in un'altra
   (finestra anonima) come `operatore`.

## Il percorso (circa 10 minuti)

| # | Dove | Cosa fare | Cosa dire |
|---|---|---|---|
| 1 | Nuova pianificazione | Scrivere «Pianifica le commesse C-101, C-102, C-103, C-105, C-106, C-107, C-108, C-109 e C-110 per la prossima settimana.» → **Interpreta** | Il pianificatore scrive come parlerebbe. Oggi la lettura è a regole, in futuro un LLM: il sistema propone, l'utente controlla. |
| 2 | Modulo dell'interpretazione | Mostrare periodo lun–ven, 9 commesse, fermo della CNC 2 di martedì, cursori 5 / 5 / 2 | I cursori iniziali vengono dal profilo del dominio (FACTORY). Il fermo è un vincolo rigido letto dalla configurazione. |
| 3 | | **Genera i 3 piani** | Il backend manda la stessa ProblemSpec al servizio AI con tre pesi diversi, più ATC ed EDD come confronto. Meno di un secondo. |
| 4 | Schede dei piani | Confrontare Bilanciato con ATC ed EDD | Il Bilanciato fa ritardare 2 commesse, ATC 3, EDD 5; e ritarda solo commesse a priorità bassa (ritardo pesato 875 contro 960 e 1875). Ogni piano è della policy appresa, non di una regola. |
| 5 | Gantt del Bilanciato | **Tutto il periodo**, poi clic su una barra | Si vede il fermo della CNC 2 e il dettaglio dell'attività. Il piano è ammissibile per costruzione e il backend lo ricontrolla. |
| 6 | | **Approva** il Bilanciato | L'AI propone, il pianificatore decide: niente va in esecuzione senza approvazione. Gli altri due piani passano a «sostituito». |
| 7 | Finestra `operatore` | Modulo di segnalazione: tipo **Guasto**, risorsa **Saldatrice S1** (WELD1), una nota | L'operatore segnala il problema dalla sua pagina; diventa un avviso per il pianificatore. Il giorno della demo l'operatore non ha attività (il piano è per la settimana dopo): il modulo funziona lo stesso e il backend collega l'avviso al piano approvato che usa la S1. **Prima**, nel Gantt approvato, controllare che la S1 abbia attività; se no, usare la S2. |
| 8 | Dashboard `pianificatore` | Aprire l'avviso → **Ripianifica**; in «Fino a quando resterà ferma» mettere **lunedì alle 17** | La ripianificazione riparte da adesso: le attività iniziate restano dove sono, il resto si ricalcola. |
| 9 | | Confrontare i nuovi piani e **approvare** | Il piano di partenza passa a «sostituito», l'avviso si chiude, il fermo resta nella configurazione. |
| 10 | Pagina Modello AI | `m2-lgbm-1.0.0` attivo | Vedi le risposte pronte qui sotto. |

**Perché la S1 con una fine del guasto.** Il 10 dicembre, sulla spec della demo fuori dal DB, ho tolto a una
risorsa un giorno o più della settimana: con WELD1 o WELD2 (qualunque finestra provata) e con CNC2 ferma martedì o
mercoledì i tre piani restano della policy e il Bilanciato batte ATC ed EDD; con CNC2 ferma lunedì (o lunedì e
martedì) i tre piani li firma ATC. È solo un filtro: una ripianificazione vera parte da adesso e il 18 dicembre può
usare anche il resto di venerdì, cosa che questa prova non simula. La scelta va confermata sul DB ricreato. Da
evitare:

- **LASER, QC, PAINT, PRESS**: sono le uniche per le loro attività. Senza fine del guasto la ripianificazione
  fallisce («Nessun piano ammissibile»); con una fine, nella prova i tre piani li ha firmati ATC (il frontend li
  chiama «riserva») ed EDD non ha trovato un piano.
- **Guasto senza fine sulla CNC 1**: nella prova del 10 dicembre i tre piani erano uguali ed EDD era migliore della
  policy (0 commesse in ritardo contro 1).

La ripianificazione va **provata sul DB ricreato** con la risorsa e la fine scelte: i numeri della prova del 10
dicembre non valgono, perché il DB conteneva i fermi delle prove precedenti.

## Risposte pronte

I numeri qui sotto sono della settimana 14–18 dicembre: **da rimisurare sul DB ricreato** (vedi sopra).

**«Scarto dall'ottimo 43,7%»** (pagina Modello AI). È il confronto con il teacher CP-SAT, un risolutore esatto che
usiamo solo offline per addestrare: in media 4–6 s per istanza sui dataset sintetici (5,9 s FACTORY, 3,9 s PA, con un
limite di tempo, e non sempre arriva all'ottimo), contro 14 ms della policy. Il criterio di M1 era battere la
migliore regola di dispatching, ed è passato: **−11,4%** di costo sul test set, meglio della migliore regola in 3
istanze su 4 (E9). Con il portafoglio del servizio (policy o regola, la più economica) si arriva a −19,9% su val
(E10). Il 43,7% è lo spazio che resta per la rete neurale (M2) e per DAgger.

**«ATC sembra meglio nella tabella di confronto»** (14 h contro 14 h 35 di ritardo). La tabella mostra il ritardo
**non pesato**. Il piano della policy fa ritardare meno commesse (2 contro 3) e solo quelle a priorità bassa: il
ritardo pesato, quello che il pianificatore ha chiesto di minimizzare, è 875 contro 960. Si vede nelle schede dei
piani e nel Gantt.

**«Perché Bilanciato e Veloce sono uguali?»** Il Veloce si distingue perché dà più peso alla fine dei lavori. Su
questo scenario tutti i piani trovati finiscono allo stesso minuto (1440, fine della settimana con le commesse
date), quindi quel peso non sceglie niente, e lo stesso piano è il migliore sia per i pesi del Bilanciato sia per
quelli del Veloce. Misurato il 10 dicembre: resta così anche con il cursore dei setup a 5 e a 7. **Non muovere i
cursori in demo aspettandosi che i due piani si separino.** I piani si separano quando una commessa può davvero
finire prima o dopo (settimana meno piena).
*(Da rivedere se si cambia la formula dei pesi o il portafoglio: vedi le domande aperte in `prompt_backend_m2.md`.)*

**«Perché l'Economico costa più del Bilanciato?»** Il costo mostrato conta solo le ore di lavorazione per la
tariffa delle macchine: l'Economico sceglie macchine un po' più care per risparmiare 60 minuti di setup, e i setup
non sono nel costo. Contando anche i setup a tariffa oraria, l'Economico costa meno (4.414 € contro 4.435 €).
*(Da rivedere se si cambia il calcolo del costo.)*

**«Perché il piano ripianificato è migliore di quello di partenza?»** La ripianificazione parte da adesso, anche
se il piano approvato cominciava la settimana dopo: il tempo che resta oggi diventa capacità in più. Nella prova
del 10 dicembre con la CNC 1 ferma il nuovo piano aveva 1 commessa in ritardo contro le 2 di partenza per questo
motivo, non perché il guasto aiuti. È una scelta del backend, documentata; se si decide che una ripianificazione di
un piano non ancora iniziato parta dall'inizio del piano, questa risposta cambia.

**«Usate CP-SAT in produzione?»** No: solo offline, come insegnante. In esercizio il piano lo costruisce il
dispatcher con la policy appresa; se la policy non c'è, ATC ed EDD.

## Piano B

| Cosa succede | Cosa fare |
|---|---|
| Il login dà errore, o il backend risponde ma non carica niente | Quasi sempre è MySQL fermo (successo il 10 dicembre: OrbStack spento). `./scripts/demo.sh` avvia OrbStack e il container senza perdere dati. |
| Il servizio AI cade | La richiesta finisce in FAILED con «servizio AI non raggiungibile»: è il comportamento previsto, si può mostrare. Poi `./scripts/demo.sh` lo riavvia (il modello è in `dati/modelli/pubblicati/m2-lgbm-1.0.0`). |
| Il frontend non si apre | `./scripts/demo.sh` lo riavvia; in alternativa si mostra il percorso in Swagger (`http://localhost:8080/swagger-ui.html`) o con `scripts/demo_e2e.py`. |
| I numeri non sono quelli attesi | Probabilmente il DB contiene prove precedenti: `./scripts/demo.sh --check` lo dice. Si va avanti e si spiega cosa si vede: il confronto con ATC ed EDD resta. |
| La ripianificazione fallisce | Risorsa senza alternative e guasto senza fine: il messaggio lo spiega e l'avviso torna aperto. Ripetere con la S1 e una fine. |

I log dei servizi avviati da `scripts/demo.sh` sono in `$TMPDIR/flowsync-demo/`.
