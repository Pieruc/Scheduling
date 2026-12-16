#!/usr/bin/env bash
# Avvia tutto FlowSync: MySQL, servizio AI (M1 + M2), LLM (LM Studio), backend, frontend; poi apre il browser.
#
#   ./scripts/avvia.sh              database vuoto (solo utenti) + LLM: l'impianto lo carichi tu dal frontend;
#                                   il database resta tra un avvio e l'altro
#   ./scripts/avvia.sh officina     l'officina della demo del 18 dicembre (seed), con LLM: ricrea il database da capo
#                                   a ogni avvio, come ./scripts/demo.sh
#   ./scripts/avvia.sh --senza-llm  senza LLM: la richiesta la leggono le regole (si combina: ./scripts/avvia.sh officina --senza-llm)
#
# Fa partire solo quello che non è già acceso e controlla che risponda (è ./scripts/demo.sh con le opzioni giuste).
# Per spegnere: ./scripts/ferma.sh   (./scripts/ferma.sh --pulisci cancella anche il database)
# Se il database contiene l'altro tipo di dati (vuoto / officina), si ferma e dice di ripulirlo con ./scripts/ferma.sh --pulisci.
set -uo pipefail
cd "$(dirname "$0")/.."     # la cartella della repo (Scheduling/)

opts=(--vuoto --llm --tieni-db)
for arg in "$@"; do
  case "$arg" in
    officina)    opts=("${opts[@]/--vuoto}"); opts=("${opts[@]/--tieni-db}") ;;
    vuoto)       ;;
    --senza-llm) opts=("${opts[@]/--llm}") ;;
    -h|--help)   sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "Opzione sconosciuta: $arg (vedi ./scripts/avvia.sh --help)"; exit 2 ;;
  esac
done
args=(); for o in "${opts[@]}"; do [[ -n "$o" ]] && args+=("$o"); done

./scripts/demo.sh "${args[@]}" || exit 1
LOGS="${TMPDIR:-/tmp}/flowsync-demo"
echo
echo "Log:    $LOGS/{ai,backend,frontend}.log   (es. tail -f $LOGS/backend.log)"
echo "Utenti: amministratore (configurazione), pianificatore (commesse e piani), operatore; password demo"
echo "Spegni: ./scripts/ferma.sh"
open http://localhost:5173 2>/dev/null || true
