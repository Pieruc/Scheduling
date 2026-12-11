"""La rete neurale più piccola possibile per M2, per imparare come si costruisce e si addestra.

È materiale di studio: il servizio non la usa, non salva niente e non legge mai lo split di test.

Da code/ai:
    .venv/bin/python ../../progetto/note/impara_rete_m2.py             # addestra (meno di un minuto)
    .venv/bin/python ../../progetto/note/impara_rete_m2.py --piani     # alla fine costruisce anche i piani
    .venv/bin/python ../../progetto/note/impara_rete_m2.py --passi 100 --epoche 60   # overfitting dal vivo
"""

import argparse
import csv
import math
from pathlib import Path

import torch
from torch import nn

from m2.features import FEATURE_NAMES          # i nomi delle 23 feature

RADICE = Path(__file__).resolve().parents[2]
DATI = RADICE / "dati/datasets/v1"


# 1. I DATI ------------------------------------------------------------------------------------
def leggi(split, max_passi=None):
    """X: una riga per candidato (23 numeri). gruppo: a quale passo appartiene. y: 1 = mossa del teacher."""
    X, y, gruppo, visti = [], [], [], {}
    with (DATI / f"{split}.csv").open() as f:
        for r in csv.DictReader(f):
            chiave = (r["instance"], r["step"])
            if chiave not in visti:
                if max_passi and len(visti) == max_passi:
                    break
                visti[chiave] = len(visti)
            X.append([float(r[n]) for n in FEATURE_NAMES])
            y.append(float(r["label"]))
            gruppo.append(visti[chiave])
    return torch.tensor(X), torch.tensor(y), torch.tensor(gruppo)


# 2. IL MODELLO --------------------------------------------------------------------------------
def crea_rete(nascosti):
    """23 numeri di un candidato -> 1 punteggio."""
    return nn.Sequential(
        nn.Linear(23, nascosti), nn.ReLU(),
        nn.Linear(nascosti, nascosti), nn.ReLU(),
        nn.Linear(nascosti, 1),
    )


# 3. LA PERDITA --------------------------------------------------------------------------------
def perdita(punteggi, y, gruppo):
    """Softmax tra i candidati dello stesso passo, poi -log della probabilità data alla mossa giusta."""
    n = int(gruppo.max()) + 1
    massimo = torch.full((n,), -math.inf).scatter_reduce(0, gruppo, punteggi.detach(), "amax")
    esp = torch.exp(punteggi - massimo[gruppo])                 # si toglie il massimo: evita numeri enormi
    somma = torch.zeros(n).scatter_add(0, gruppo, esp)
    log_prob = punteggi - massimo[gruppo] - torch.log(somma[gruppo])
    return -(log_prob * y).sum() / n


def accuratezza(punteggi, y, gruppo):
    """In quanti passi il candidato col punteggio più alto è quello del teacher (a pari punteggio vale il primo:
    contare tutti i pari darebbe quasi 100% a una rete rotta, che dà lo stesso punteggio a tutti)."""
    n = int(gruppo.max()) + 1
    massimo = torch.full((n,), -math.inf).scatter_reduce(0, gruppo, punteggi, "amax")
    primi = torch.nonzero(punteggi == massimo[gruppo]).squeeze(1)
    scelta = torch.full((n,), len(punteggi)).scatter_reduce(0, gruppo[primi], primi, "amin")
    return y[scelta].sum().item() / n


# 4. L'ADDESTRAMENTO ---------------------------------------------------------------------------
def addestra(rete, train, val, epoche, lr, passi_per_batch=128):
    X, y, gruppo = train
    n = int(gruppo.max()) + 1
    inizio = torch.searchsorted(gruppo, torch.arange(n))        # prima riga di ogni passo
    fine = torch.cat([inizio[1:], torch.tensor([len(gruppo)])])
    ottimizzatore = torch.optim.AdamW(rete.parameters(), lr=lr, weight_decay=1e-4)
    migliore, pesi_migliori = math.inf, None

    print(f"{'epoca':>5} {'perdita train':>14} {'perdita val':>12} {'giuste train':>13} {'giuste val':>11}")
    for epoca in range(epoche + 1):                             # epoca 0 = prima di imparare
        if epoca:
            for blocco in torch.randperm(n).split(passi_per_batch):
                righe = torch.cat([torch.arange(inizio[g], fine[g]) for g in blocco])
                g_locale = torch.repeat_interleave(torch.arange(len(blocco)), fine[blocco] - inizio[blocco])
                punteggi = rete(X[righe]).squeeze(1)            # a) prova
                errore = perdita(punteggi, y[righe], g_locale)  # b) misura l'errore
                ottimizzatore.zero_grad()
                errore.backward()                               # c) colpa di ogni peso (gradiente)
                ottimizzatore.step()                            # d) correggi i pesi
        with torch.no_grad():
            pt, pv = rete(X).squeeze(1), rete(val[0]).squeeze(1)
            lt, lv = perdita(pt, y, gruppo).item(), perdita(pv, val[1], val[2]).item()
        segno = ""
        if lv < migliore:
            migliore, segno = lv, "  <- migliore"
            pesi_migliori = {k: v.clone() for k, v in rete.state_dict().items()}
        if epoca <= 3 or epoca % max(epoche // 10, 1) == 0 or segno and epoca == epoche:
            print(f"{epoca:5} {lt:14.3f} {lv:12.3f} {accuratezza(pt, y, gruppo):13.1%} "
                  f"{accuratezza(pv, val[1], val[2]):11.1%}{segno}")
    rete.load_state_dict(pesi_migliori)                         # early stopping: si tiene la migliore su val


# 5. LA PROVA VERA: I PIANI --------------------------------------------------------------------
def prova_piani(rete, media, scarto):
    """La rete guida il dispatcher sulle istanze di val: quanto costano i piani rispetto alla migliore regola?"""
    from m2.evaluate import load_cases, evaluate, format_summary, summarize
    from m2.policy import rule_from_scorer

    def scorer(righe):
        with torch.no_grad():
            return rete((torch.tensor(righe) - media) / scarto).squeeze(1).tolist()

    casi = load_cases(RADICE / "dati/generated", DATI / "manifest.json", "val")
    righe = evaluate(casi, {"RETE": lambda: rule_from_scorer(scorer)})
    print("\n".join(format_summary(summarize(righe))))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--epoche", type=int, default=20)
    ap.add_argument("--lr", type=float, default=1e-3, help="quanto è grande ogni correzione")
    ap.add_argument("--nascosti", type=int, default=64, help="neuroni per strato")
    ap.add_argument("--passi", type=int, help="usa solo i primi N passi di train (per vedere l'overfitting)")
    ap.add_argument("--piani", action="store_true", help="alla fine costruisce i piani di val")
    ap.add_argument("--seme", type=int, default=0)
    a = ap.parse_args()
    torch.manual_seed(a.seme)
    torch.set_num_threads(2)

    X, y, g = leggi("train", a.passi)
    Xv, yv, gv = leggi("val")
    media, scarto = X.mean(0), X.std(0).clamp_min(1e-6)         # si calcolano SOLO su train
    X, Xv = (X - media) / scarto, (Xv - media) / scarto

    rete = crea_rete(a.nascosti)
    print(f"train: {int(g.max()) + 1} passi, {len(X)} candidati | val: {int(gv.max()) + 1} passi, {len(Xv)} candidati")
    print(f"pesi da imparare: {sum(p.numel() for p in rete.parameters())}\n")
    addestra(rete, (X, y, g), (Xv, yv, gv), a.epoche, a.lr)

    # un passo vero di val, per vedere cosa decide la rete
    passo = next(i for i in range(int(gv.max())) if (gv == i).sum() == 4)
    s = rete(Xv[gv == passo]).squeeze(1).detach()
    print("\nUn passo di val con 4 candidati:")
    for i, (p, pr, e) in enumerate(zip(s, torch.softmax(s, 0), yv[gv == passo])):
        print(f"  candidato {i}: punteggio {p:6.2f}  probabilità {pr:5.1%}{'  <- mossa del teacher' if e else ''}")
    if a.piani:
        prova_piani(rete, media, scarto)
