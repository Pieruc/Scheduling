# Creare da zero una policy neurale come M2: teoria e pratica

Documento di studio (9 dicembre 2026). Spiega cosa serve per costruire da zero una rete neurale che fa da
policy del dispatcher, come M2, e per farla funzionare in esercizio. Ogni parte ha due livelli:

- **la teoria**: perché si fa così, con le formule essenziali;
- **nel progetto**: dove sta o dove andrà nel codice di FlowSync, e i numeri misurati finora.

I numeri vengono da `code/ai/docs/esperimenti.md` (E6–E10) e le scelte da `code/ai/docs/decisioni.md`. Le parti
sulla GNN descrivono il piano della fase 4, non codice che esiste già.

## Indice

1. [Il problema da imparare](#1-il-problema-da-imparare)
2. [Cosa deve esistere prima della rete](#2-cosa-deve-esistere-prima-della-rete)
3. [Il dataset di imitazione](#3-il-dataset-di-imitazione)
4. [Come rappresentare lo stato](#4-come-rappresentare-lo-stato)
5. [L'architettura: una rete sui grafi](#5-larchitettura-una-rete-sui-grafi)
6. [La funzione di perdita](#6-la-funzione-di-perdita)
7. [L'addestramento](#7-laddestramento)
8. [L'errore che si accumula e DAgger](#8-lerrore-che-si-accumula-e-dagger)
9. [La valutazione](#9-la-valutazione)
10. [La messa in esercizio](#10-la-messa-in-esercizio)
11. [Cosa va storto e come accorgersene](#11-cosa-va-storto-e-come-accorgersene)
12. [Il piano concreto nel progetto](#12-il-piano-concreto-nel-progetto)
13. [Bibliografia](#13-bibliografia)

**Mappa in una tabella**

| Passo | Cosa produce | Nel progetto | Stato |
|---|---|---|---|
| Simulatore con candidati ammissibili | l'ambiente in cui la policy decide | `dispatcher/simulator.py` | fatto |
| Istanze e split | i problemi su cui imparare e misurare | `dispatcher/generator.py`, `dati/generated` | fatto |
| Teacher | le decisioni da imitare | `m2/teacher.py` (CP-SAT, solo offline) | fatto |
| Banco di valutazione | il metro, fissato prima | `m2/evaluate.py` | fatto |
| Dataset di imitazione | un esempio per passo | `m2/dataset.py`, `dati/datasets/v1` | fatto (tabellare) |
| Stato come grafo | l'input della rete | `build_state`, passo 4a | da fare |
| Rete, perdita, training | i pesi del modello | passi 4b–4d | da fare |
| DAgger | etichette sugli stati della policy | passo 4e | da fare |
| Esercizio | la policy dentro il servizio | `m2.gnn_serving`, passo 4f | da fare |

---

## 1. Il problema da imparare

### 1.1 Lo scheduling come sequenza di decisioni

Un piano non si produce in un colpo solo: il dispatcher lo costruisce **una mossa alla volta**. A ogni passo $t$:

1. lo **stato** $s_t$ è il piano parziale: cosa è già schedulato, quando si liberano le risorse, cosa resta;
2. le **azioni** possibili sono i candidati $A(s_t) = \{a_1, \dots, a_n\}$, coppie (attività, modo) già ammissibili
   rispetto a precedenze, capacità, turni, fermi, competenze e setup;
3. una **policy** $\pi$ sceglie un candidato $a_t \in A(s_t)$;
4. il dispatcher lo applica e passa allo stato $s_{t+1}$, in modo **deterministico**.

Dopo $T$ passi (uno per attività) il piano è completo e se ne misura il **costo composto**:

$$
J(\text{piano}) = \sum_k w_k \, \frac{f_k(\text{piano})}{\sigma_k}
$$

dove $f_k$ sono gli obiettivi (makespan, ritardo pesato, setup), $w_k$ i pesi scelti dal pianificatore e
$\sigma_k$ le scale che rendono confrontabili obiettivi in unità diverse (`objective.cost`, `objective.scales`).

In termini formali è un **processo decisionale di Markov** (MDP) deterministico, con costo solo alla fine. Imparare
M2 vuol dire imparare una funzione

$$
\pi_\theta(a \mid s) \quad\text{con}\quad a \in A(s)
$$

che, giocata passo dopo passo, dia piani con $J$ basso. $\theta$ sono i parametri della rete.

### 1.2 Perché una policy e non un ottimizzatore

- **Tempo.** CP-SAT trova piani quasi ottimi, ma impiega secondi o minuti e, nel progetto, non può stare in
  esercizio. Una policy decide in millisecondi: il pilota costruisce un piano in circa 14 ms.
- **Ammissibilità per costruzione.** La policy sceglie solo tra mosse che il dispatcher ha già verificato: qualunque
  cosa faccia la rete, il piano rispetta i vincoli. La rete decide la **qualità**, mai l'**ammissibilità**. È il
  motivo per cui non servono penalità o correzioni a valle.
- **Generalizzazione.** Una buona policy non memorizza istanze: impara criteri di scelta che valgono su problemi di
  taglia e forma diverse.

### 1.3 Tre modi di addestrare una policy

| Metodo | Idea | Pro | Contro |
|---|---|---|---|
| **Behavior cloning** (imitazione supervisionata) | un esperto risolve le istanze; la rete impara a scegliere la sua mossa | stabile, veloce, è un normale problema supervisionato | vede solo stati "buoni": sbaglia sempre di più quando esce dalla strada dell'esperto (§8) |
| **DAgger** | come sopra, ma si chiede all'esperto cosa farebbe negli stati raggiunti dalla policy | corregge l'errore che si accumula, garanzie teoriche | serve un esperto interrogabile da uno stato qualsiasi: costoso |
| **Reinforcement learning** (REINFORCE, PPO) | la rete prova, riceve il costo del piano, si aggiusta | non serve un esperto, può superarlo | instabile, molte simulazioni, difficile da mettere a punto |

**Scelta del progetto:** imitazione di CP-SAT, poi DAgger. L'RL resta un'estensione possibile per rifinire una
policy già buona.

---

## 2. Cosa deve esistere prima della rete

La rete è l'ultimo pezzo. Senza questi cinque prerequisiti non si può né addestrarla né sapere se funziona.

### 2.1 Un simulatore con un'interfaccia per chi decide

Il dispatcher espone i candidati di ogni passo e accetta una funzione che sceglie:

```python
Rule = Callable[[Dispatcher, list[Candidate]], Candidate]      # dispatcher/simulator.py
```

EDD, ATC, il pilota e la futura GNN sono tutte `Rule`. Tre proprietà sono indispensabili:

- **determinismo**: stessa istanza e stesse scelte devono dare lo stesso piano, altrimenti etichette e valutazioni
  non sono ripetibili;
- **verifica indipendente**: `check_plan` ricontrolla ogni piano con codice diverso dal dispatcher (decisione R6);
- **KPI calcolati dal codice**: `compute_kpis` sul piano finito, mai stimati dal modello.

### 2.2 Istanze e split

- **Generatore** con profili di dominio (FACTORY, PA): 400 istanze, 200 per profilo (E6).
- **Split per istanza**, non per passo: 70/15/15 con seme 0, cioè 287 / 64 / 49 istanze (E7). Se passi della stessa
  istanza finissero sia in training sia in test, la rete vedrebbe in test situazioni quasi identiche a quelle
  imparate (*leakage*) e i numeri sarebbero ottimisti.
- **Ruoli fissi**: *train* per imparare, *val* per scegliere (iperparametri, epoche, modelli), *test* una volta sola
  per il verdetto (V4).

### 2.3 Un esperto da imitare

Il teacher (`m2/teacher.py`) risolve ogni istanza con CP-SAT (E6):

- 10 s per istanza, 8 thread, soluzione di partenza (*hint*) dalla migliore tra EDD e ATC;
- FACTORY: 95 istanze su 200 all'ottimo dimostrato, costo −27,9% rispetto alla migliore regola;
- PA: 141 su 200 all'ottimo, −32,8%.

Due accortezze:

- con più thread CP-SAT **non è deterministico**: si salvano le soluzioni e il dataset si costruisce da quelle (T5);
- il teacher sta **solo offline**. In esercizio c'è la policy.

### 2.4 Il tetto dell'imitatore

Le soluzioni di CP-SAT si **rigiocano** nel dispatcher, mossa per mossa. Non sempre si riproducono esattamente: il
dispatcher accoda le attività sulle risorse e non le inserisce nei buchi (R3). Il piano rigiocato è il meglio che un
imitatore perfetto possa ottenere (E7):

| Profilo | Rigiocato vs teacher | Rigiocato vs migliore regola |
|---|---|---|
| FACTORY | +3,2% | −26,0% |
| PA | +5,0% | −30,3% |

È un numero da conoscere **prima** di addestrare: dice quanto si può guadagnare al massimo, ed evita di cercare
nella rete un difetto che sta nel simulatore.

### 2.5 Un banco di valutazione e un criterio fissato prima

`m2/evaluate.py` gioca una policy su tutte le istanze di uno split e misura il costo dei piani finiti. Le regole del
metro (V1–V5):

- si misura il **piano**, non la singola mossa: un errore all'inizio pesa più di dieci alla fine;
- il riferimento è la **migliore regola** per istanza (EDD e ATC con k = 0,5 / 1 / 2 / 4), non una regola sola;
- la media è **geometrica** sui rapporti di costo, così poche istanze anomale non dominano;
- il criterio di successo si scrive **prima** di vedere i risultati.

---

## 3. Il dataset di imitazione

### 3.1 Un esempio per passo

Rigiocando il teacher, a ogni passo si salvano:

- lo stato (o le informazioni per ricostruirlo);
- i candidati, ognuno con le sue feature;
- l'**etichetta**: quale candidato corrisponde alla mossa del teacher.

Ogni passo è un **gruppo**: la domanda "quale di questi candidati?" ha senso solo dentro il passo. Dataset v1 (E7):

| Split | Istanze | Passi (gruppi) | Righe (candidati) |
|---|---|---|---|
| train | 287 | 16.198 | 178.550 |
| val | 64 | 3.472 | 35.458 |
| test | 49 | 2.705 | 24.170 |

In media 7,4 candidati per passo su FACTORY e 12,8 su PA. Una policy che sceglie a caso indovina la mossa del
teacher nel 16,4% dei passi di val (E9).

### 3.2 Problemi da gestire

- **Passi senza scelta.** Con un solo candidato non c'è niente da imparare (4,5% dei passi su FACTORY): si escludono
  dalla perdita, o si tengono sapendo che gonfiano l'accuratezza.
- **Mosse equivalenti.** Due candidati possono portare allo stesso piano, o a piani di costo uguale. Un'etichetta
  "uno solo è giusto" è allora rumorosa. Rimedio: etichette multiple (§6.3).
- **Istanze di peso diverso.** Un'istanza con 200 attività produce 200 esempi, una con 20 ne produce 20: senza
  correzione la rete impara soprattutto le istanze grandi. Si può pesare ogni passo con $1/T_{\text{istanza}}$.
- **Mosse non riproducibili.** Se la mossa del teacher non è tra i candidati del dispatcher, si sceglie il candidato
  più vicino (stessa attività, stesso modo, inizio più vicino) e si registra quanto spesso succede.
- **Stessa funzione per le feature** in training e in esercizio (`features.py`): se le feature si calcolano in due
  posti, prima o poi divergono e la rete in esercizio vede numeri mai visti.

---

## 4. Come rappresentare lo stato

### 4.1 Proprietà che la rappresentazione deve avere

| Proprietà | Perché | Come si ottiene |
|---|---|---|
| Dimensione variabile | ogni istanza ha un numero diverso di attività e risorse | grafi, o un vettore per candidato |
| Invarianza all'ordine | rinominare le attività non deve cambiare la scelta | operazioni simmetriche (somma, media, attenzione) |
| Invarianza di scala | minuti di fabbrica e ore di PA devono sembrare simili | tempi divisi per la durata media rimasta $p$, relativi all'istante $t$ |
| Informazione sufficiente | la mossa migliore dipende da ciò che succede dopo | precedenze, carico delle risorse, scadenze |

### 4.2 Feature tabellari: la soluzione del pilota

Il pilota descrive ogni candidato con **23 numeri** (`m2/features.py`), tutti normalizzati:

- **del candidato** (17): durata, attesa prima di iniziare, fine, setup, se è il modo più veloce, numero di modi,
  lavoro che resta nel job, successori diretti, slack rispetto alla scadenza, ritardo minimo se scelto ora, peso del
  job, indice ATC relativo, rango della scadenza e della fine tra i candidati, carico delle risorse del modo;
- **dello stato** (6, uguali per tutti i candidati del passo): i tre pesi dell'obiettivo, avanzamento, numero di
  candidati, tempo relativo al lower bound del makespan.

**Limite.** Ogni candidato è visto da solo, con poche informazioni sul resto del problema: la rete non sa, per
esempio, che due attività in attesa competono per la stessa macchina tra tre passi. È uno dei due motivi per cui il
pilota resta lontano dal teacher (+43,7% su test).

### 4.3 Lo stato come grafo eterogeneo

Un grafo rappresenta direttamente la struttura del problema. Nel progetto (passo 4a) i tipi di nodo sono tre:

| Nodo | Uno per | Feature (esempi) |
|---|---|---|
| `activity` | attività non ancora schedulata | durata minima / $p$, lavoro restante nel job, slack, peso del job, numero di successori |
| `mode` | candidato del passo (attività, modo) | le 23 feature di oggi |
| `resource` | risorsa | quando si libera / $p$, carico residuo che può andare solo su di lei, capacità |

E gli archi, ognuno con il suo inverso perché l'informazione circoli nei due sensi:

| Arco | Significato |
|---|---|
| `activity → activity` (`precedes`) | precedenza tra attività non schedulate |
| `mode → activity` (`executes`) | il modo esegue quell'attività |
| `mode → resource` (`uses`) | il modo occupa quella risorsa |

Più un vettore **globale** $g$: i pesi dell'obiettivo, l'avanzamento, il tempo relativo.

Esempio con due commesse, J1 = (A → B) e J2 = (C), dove B e C possono andare entrambe sulla fresa F1:

```
   activity A ──precedes──> activity B <──executes── mode (B, F1) ──uses──> resource F1
                                                                               ^
                            activity C <──executes── mode (C, F1) ──uses──────┘
```

Dopo un passo di *message passing* il nodo F1 "sa" che due candidati lo contendono; dopo due passi il modo (B, F1)
"sa" che sulla stessa risorsa c'è anche C, e quanto è urgente.

**Regole pratiche.**

- Una sola funzione `build_state(dispatcher, candidati, ctx) -> HeteroData` (PyTorch Geometric), usata sia per il
  dataset sia in esercizio, come oggi `features.py`.
- I nodi `mode` sono solo quelli candidati al passo: la rete dà un punteggio solo a loro.
- Le feature nuove (di `activity` e `resource`) vanno scritte una volta, normalizzate come le altre e documentate.
- I grafi si costruiscono a ogni passo: conviene un aggiornamento incrementale se il tempo diventa un problema
  (§10.2).

---

## 5. L'architettura: una rete sui grafi

### 5.1 Il message passing

Una rete sui grafi (GNN) aggiorna la rappresentazione $h_v$ di ogni nodo combinando quella dei vicini. Al livello
$l$:

$$
m_v^{(l)} = \bigoplus_{u \in \mathcal{N}(v)} \psi^{(l)}\!\left(h_u^{(l)}, h_v^{(l)}\right),
\qquad
h_v^{(l+1)} = \phi^{(l)}\!\left(h_v^{(l)}, m_v^{(l)}\right)
$$

- $\psi$ calcola il messaggio da ogni vicino;
- $\bigoplus$ è un'aggregazione simmetrica (somma, media, massimo, attenzione): è lei a dare l'invarianza all'ordine;
- $\phi$ aggiorna il nodo.

Dopo $L$ livelli ogni nodo conosce il suo vicinato fino a distanza $L$ (il *raggio*).

### 5.2 Le varianti principali

| Strato | Aggregazione | Quando usarlo |
|---|---|---|
| GCN (Kipf e Welling) | media pesata dal grado | grafi omogenei, punto di partenza storico |
| GraphSAGE (Hamilton et al.) | media o massimo, più il nodo stesso concatenato | robusto, veloce, buon default |
| GAT (Veličković et al.) | media pesata da un'attenzione appresa | quando alcuni vicini contano più di altri (es. il successore più urgente) |
| R-GCN / `HeteroConv` | una trasformazione diversa per ogni tipo di arco | grafi eterogenei come il nostro |

In PyTorch Geometric `HeteroConv` combina uno strato per ogni tipo di arco (per esempio `SAGEConv` su `precedes`,
`GATConv` su `uses`) e somma i messaggi che arrivano a ogni nodo.

### 5.3 La rete proposta per M2

```
feature grezze ──> encoder per tipo (Linear → d=64)
               ──> L = 2–3 strati HeteroConv, con connessione residua e LayerNorm
               ──> per ogni nodo mode candidato:
                       z = [ h_mode , h_activity , h_resource , g ]
                       s = MLP(z)   (64 → 64 → 1)
               ──> un punteggio s_i per candidato
```

- **Encoder per tipo.** Ogni tipo di nodo ha feature di numero e significato diversi: un `Linear` per tipo le porta
  tutte nello spazio comune di dimensione $d = 64$.
- **Profondità.** Due o tre strati bastano per "vedere" la contesa sulle risorse e il successore diretto. Più strati
  allargano il raggio ma tendono a rendere simili tutti i nodi (*over-smoothing*, Li et al. 2018): le connessioni
  residue ($h^{(l+1)} = h^{(l)} + \text{strato}(h^{(l)})$) lo attenuano.
- **Contesto globale $g$.** I pesi dell'obiettivo devono entrare **in ogni punteggio**, concatenati come sopra o
  con una modulazione (FiLM: $\gamma(g) \odot h + \beta(g)$). Il pilota li usa poco: in E10, su val, 31 piani
  scelti su 64 vengono dalla policy costruita con i pesi di una variante diversa da quelli della richiesta. È l'altro difetto che la GNN deve
  correggere.
- **Dimensione.** Con $d = 64$, tre strati e sei tipi di arco la rete ha nell'ordine di $10^5$ parametri: piccola, si addestra
  su CPU o su GPU Apple (MPS).

---

## 6. La funzione di perdita

### 6.1 Softmax sui candidati del passo

La rete dà un punteggio $s_i$ a ogni candidato. Dentro il passo i punteggi diventano probabilità:

$$
\pi_\theta(a_i \mid s) = \frac{e^{s_i}}{\sum_{j \in A(s)} e^{s_j}}
$$

e la perdita è la **cross-entropy** sulla mossa del teacher $y$:

$$
\mathcal{L}(s) = -\log \pi_\theta(a_y \mid s)
$$

mediata sui passi del batch. È un problema di *ranking* con una lista per passo (*listwise*): conta solo l'ordine
dei candidati dello stesso passo, mai il confronto tra passi diversi.

### 6.2 Come si calcola su un batch

In un batch ci sono molti passi con numeri diversi di candidati. Ogni candidato porta l'indice del suo passo, e la
softmax si fa per gruppo:

```python
from torch_geometric.utils import softmax                # softmax per gruppo
logp = torch.log(softmax(scores, index=step_of_candidate) + 1e-12)
loss = -(logp * is_teacher_move).sum() / n_steps
```

### 6.3 Varianti utili

- **Etichette multiple.** Se più candidati sono equivalenti all'insieme $Y$:
  $\mathcal{L} = -\log \sum_{i \in Y} \pi_\theta(a_i \mid s)$.
- **Pesi per passo.** $1/T_{\text{istanza}}$ per non favorire le istanze grandi (§3.2).
- **Label smoothing** (es. 0,05): rende la rete meno sicura su etichette rumorose.
- **Alternative di ranking.** Il pilota usa LambdaRank (Burges 2010), che ottimizza direttamente NDCG. Per la GNN la
  cross-entropy sui candidati è più semplice e funziona bene in questo tipo di problemi (Gasse et al. 2019).

---

## 7. L'addestramento

### 7.1 Batch di grafi

PyTorch Geometric mette più grafi in un unico grafo con componenti disconnesse: la rete li elabora insieme senza
che si mescolino. Un batch tipico: 64–256 passi.

### 7.2 Ottimizzazione

| Scelta | Valore di partenza | Nota |
|---|---|---|
| Ottimizzatore | AdamW | robusto, poca messa a punto |
| Learning rate | $10^{-3}$, poi riduzione quando val non migliora | |
| Weight decay | $10^{-4}$ | regolarizzazione |
| Gradient clipping | norma 1,0 | evita esplosioni sui primi batch |
| Epoche | 30–100, con early stopping | |
| Seme | fisso, `torch.use_deterministic_algorithms(True)` | ripetibilità |

### 7.3 Scegliere il modello sul costo dei piani, non sulla perdita

La perdita misura le **singole mosse** su stati del teacher. Ciò che conta è il **costo dei piani** costruiti dalla
policy, su stati suoi. Le due cose non vanno sempre insieme (§8). Quindi:

- a fine epoca (o ogni poche epoche) si fa giocare la policy sulle istanze di **val** con il banco;
- si tiene il checkpoint con la media geometrica più bassa rispetto alla migliore regola;
- gli iperparametri si scelgono allo stesso modo (P2 per il pilota).

### 7.4 Diagnostica minima

- **Overfit di un batch.** La rete deve arrivare quasi al 100% su 50 passi. Se non ci riesce c'è un bug (etichette,
  indici dei gruppi, feature costanti).
- **Accuratezza top-1** su val, confrontata con: caso 16,4%; pilota 51,5–52,4% (E9). Sotto il pilota qualcosa non
  va.
- **Curve** di perdita train e val: se val sale mentre train scende, la rete memorizza.
- **Costo dei piani** su val: il numero che decide.

---

## 8. L'errore che si accumula e DAgger

### 8.1 Il problema

In training la rete vede solo gli stati che attraversa il **teacher**. In esercizio, dopo il primo errore, finisce
in stati **suoi**, mai visti, dove sbaglia più facilmente, e così via. Ross, Gordon e Bagnell (2011) mostrano che con
behavior cloning, se la rete sbaglia con probabilità $\varepsilon$ sugli stati del teacher, il costo aggiuntivo su
$T$ passi può crescere come

$$
O(T^2 \varepsilon)
$$

mentre con DAgger cresce come $O(T \varepsilon)$. Con piani di decine o centinaia di passi la differenza è grande.

### 8.2 L'algoritmo

```
D ← dataset del teacher
π₁ ← addestra su D
per i = 1 … N:
    gioca πᵢ (eventualmente mescolata al teacher con probabilità βᵢ) sulle istanze di train
    negli stati visitati chiedi al teacher: "da qui, quale mossa?"
    D ← D ∪ {(stato visitato, mossa del teacher)}
    πᵢ₊₁ ← addestra su D
restituisci la πᵢ migliore su val
```

Di solito bastano 2–3 iterazioni.

### 8.3 Nel progetto

L'esperto è CP-SAT con il **prefisso fissato**: le mosse già fatte dalla policy restano, CP-SAT risolve il resto in
2–5 secondi, e la sua prima mossa diventa l'etichetta. Per contenere i costi non lo si interroga a ogni passo ma ogni
$k$ passi.

Ordine di grandezza (stima): con $k = 5$ e circa 56 passi per istanza di train (16.198 / 287) servono circa 11
chiamate per istanza; a 3 s l'una sono circa 33 s per istanza, cioè circa 2,5–3 ore per iterazione su 287 istanze
con un solo processo. Si parallelizza per istanza.

Serve che `m2/teacher.py` accetti un piano parziale fissato, e si salvano le soluzioni per la ripetibilità (T5).

---

## 9. La valutazione

### 9.1 Metriche

| Metrica | Cosa dice |
|---|---|
| Piani non ammissibili | deve essere 0 (garantito dal dispatcher, ma si controlla) |
| Media geometrica del rapporto di costo vs migliore regola | il guadagno tipico; negativo = meglio |
| Mediana dello stesso rapporto | robusta a poche istanze estreme |
| Quota di vittorie (e pareggi) | in quante istanze la policy fa meglio |
| Rapporto vs teacher e vs rigiocato | quanto margine resta |
| Tempo per piano | se sta nel budget del servizio |
| Accuratezza top-1 | secondaria, utile per la diagnosi |

### 9.2 Protocollo

- Tutto si sceglie su val; test si usa **una volta**, per il verdetto (V4).
- **Significatività.** Le istanze sono appaiate (stessa istanza, due policy): test di Wilcoxon sui rapporti, o
  intervallo di confidenza bootstrap della media geometrica. Con 49 istanze differenze di pochi punti possono essere
  rumore: tra le 18 configurazioni del pilota, tutte tra −7% e −12%, lo erano (P2).
- **Ablazioni**, per capire cosa serve davvero: senza archi di precedenza, senza contesto globale, con 1, 2 o 3
  strati.

### 9.3 Generalizzazione

Una policy utile deve reggere fuori dalla distribuzione di training:

- istanze **più grandi** di quelle di train;
- benchmark pubblici (Brandimarte per FJSP, JSPLIB per JSP);
- **profilo diverso**: addestrata su FACTORY, provata su PA.

---

## 10. La messa in esercizio

### 10.1 Formato del modello pubblicato

Come per il pilota (P3, P7), una cartella versionata che non si sovrascrive:

- i pesi (`state_dict` di PyTorch);
- `meta.json`: versione, iperparametri, versione e hash del dataset, **schema** dei nodi e delle feature,
  metriche su val e test, `loader = "m2.gnn_serving:load_policy"`;
- il record per `model_version` (contratto C).

Al caricamento lo schema salvato si confronta con quello di `build_state`: se non coincide, il modello è rifiutato.
È la stessa protezione che oggi fa `FEATURE_NAMES` per LightGBM.

### 10.2 Inferenza

- `model.eval()` e `torch.no_grad()`; su CPU, con `torch.set_num_threads` limitato (pochi candidati per passo:
  troppi thread costano più del calcolo, come per il pilota in P4).
- Il servizio esegue la policy **fino a 4 volte per chiamata** (pesi della richiesta più le varianti del
  portafoglio): il tempo per piano va misurato e tenuto lontano da `time_limit_ms`
  (5 s). Il backend fa 5 chiamate per richiesta, 3 delle quali con la policy. Oggi il portafoglio col pilota
  impiega circa 78 ms per piano (E10).
- Costruire il grafo a ogni passo è spesso più lento della rete: conviene aggiornarlo in modo incrementale.

### 10.3 Integrazione

Il loader restituisce un oggetto con `version` e `make_rule()`. Il resto non cambia:

- la `Rule` della GNN entra nel portafoglio come oggi quella del pilota;
- il servizio restituisce il piano più economico tra policy e regole, quindi non è mai peggiore delle regole;
- se la rete va in errore rispondono le regole (`FALLBACK`, P8).

### 10.4 Regola di attivazione

Un modello diventa `ACTIVE` solo se la sua valutazione non è peggiore di ATC ed EDD (contratto C). Per la GNN, a M3
(29 gennaio 2027), deve anche battere il pilota: altrimenti resta `m2-lgbm-1.0.0`.

---

## 11. Cosa va storto e come accorgersene

| Sintomo | Causa probabile | Controllo |
|---|---|---|
| La perdita non scende | etichette o indici dei gruppi sbagliati, feature costanti | overfit di un batch, statistiche delle feature |
| Accuratezza alta ma piani cattivi | errore che si accumula (§8), o accuratezza gonfiata dai passi senza scelta | costo dei piani su val, accuratezza senza i passi con un candidato |
| Buona su val, pessima in esercizio | feature calcolate diversamente online | una sola `build_state`, test che confronta le due strade |
| Ignora i pesi dell'obiettivo | i pesi non arrivano al punteggio | contesto globale nella testa (§5.3), prova con pesi estremi |
| Peggiora sulle istanze grandi | scale non normalizzate, raggio troppo piccolo | normalizzazione per $p$, prova a taglie crescenti |
| Risultati diversi a ogni run | semi non fissati, CP-SAT non deterministico | semi fissi, soluzioni del teacher salvate |
| Troppo lenta | costruzione del grafo, thread | profilazione, aggiornamento incrementale |

---

## 12. Il piano concreto nel progetto

| Passo | Cosa | Fatto quando |
|---|---|---|
| **4a** Stato come grafo | `build_state(dispatcher, candidati, ctx) -> HeteroData`; feature di `activity` e `resource` documentate | i test confrontano il grafo con il dispatcher su istanze piccole scritte a mano |
| **4b** Dataset di grafi | rigioco del teacher, un grafo per passo in `dati/graphs/v1/`; iteratore sui passi estratto da `m2/dataset.py` (codice di Leonardo) | stessi passi ed etichette del dataset v1 |
| **4c** Modello | encoder per tipo, 2–3 strati `HeteroConv`, testa sui nodi `mode`, cross-entropy per gruppo; extra `.[gnn]` (PyTorch, PyG) | overfit di un batch e accuratezza top-1 su val sopra il pilota |
| **4d** Scelta | sul costo dei piani di val con `m2/evaluate.py` (anche `--portfolio`) | una configurazione scelta, test non ancora usato |
| **4e** DAgger | CP-SAT con prefisso fissato in `m2/teacher.py`, 2–3 iterazioni | costo dei piani di val in calo a ogni iterazione |
| **4f** Esercizio | `m2.gnn_serving:load_policy`, pubblicazione, tempi misurati | il servizio carica la GNN e risponde entro il budget |
| **5** Confronto | GNN, pilota, regole, teacher su test; generalizzazione | verdetto a M3 (29 gennaio 2027) |

Ordine consigliato: 4a e 4b non dipendono dal modello e si possono fare per primi. 4e è il passo più costoso in
calcolo: conviene arrivarci con una 4c già stabile.

---

## 13. Bibliografia

- S. Ross, G. Gordon, D. Bagnell. *A Reduction of Imitation Learning and Structured Prediction to No-Regret Online
  Learning*. AISTATS 2011. (DAgger, §8)
- J. Gilmer et al. *Neural Message Passing for Quantum Chemistry*. ICML 2017. (message passing, §5.1)
- T. Kipf, M. Welling. *Semi-Supervised Classification with Graph Convolutional Networks*. ICLR 2017. (GCN)
- W. Hamilton, R. Ying, J. Leskovec. *Inductive Representation Learning on Large Graphs*. NeurIPS 2017. (GraphSAGE)
- P. Veličković et al. *Graph Attention Networks*. ICLR 2018. (GAT)
- M. Schlichtkrull et al. *Modeling Relational Data with Graph Convolutional Networks*. ESWC 2018. (R-GCN, archi
  di tipo diverso)
- Q. Li, Z. Han, X.-M. Wu. *Deeper Insights into Graph Convolutional Networks for Semi-Supervised Learning*. AAAI
  2018. (over-smoothing)
- M. Fey, J. E. Lenssen. *Fast Graph Representation Learning with PyTorch Geometric*. ICLR Workshop 2019.
- M. Gasse et al. *Exact Combinatorial Optimization with Graph Convolutional Neural Networks*. NeurIPS 2019.
  (imitazione di un esperto con una GNN, cross-entropy sui candidati)
- C. Zhang et al. *Learning to Dispatch for Job Shop Scheduling via Deep Reinforcement Learning*. NeurIPS 2020.
  (GNN sul grafo disgiuntivo per il job shop)
- W. Song et al. *Flexible Job-Shop Scheduling via Graph Neural Network and Deep Reinforcement Learning*. IEEE
  Transactions on Industrial Informatics, 2023. (grafo eterogeneo con nodi operazione e macchina, FJSP)
- Y. Bengio, A. Lodi, A. Prouvost. *Machine Learning for Combinatorial Optimization: a Methodological Tour
  d'Horizon*. European Journal of Operational Research, 2021.
- C. Burges. *From RankNet to LambdaRank to LambdaMART: An Overview*. Microsoft Research Technical Report, 2010.
  (il pilota)
