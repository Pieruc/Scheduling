#!/usr/bin/env bash
# Spegne tutto FlowSync: frontend, backend (e con lui MySQL), servizio AI, visore di M2, server di LM Studio.
#
#   ./scripts/ferma.sh            spegne, i dati restano
#   ./scripts/ferma.sh --pulisci  spegne e CANCELLA il database (volume Docker): al prossimo ./scripts/avvia.sh si riparte da zero
#
# Il modello caricato in LM Studio (anche sul PC via LM Link) resta caricato: si scarica da LM Studio.
set -uo pipefail
cd "$(dirname "$0")/.."     # la cartella della repo (Scheduling/)
CLEAN=false
case "${1:-}" in
  --pulisci) CLEAN=true ;;
  "") ;;
  *) echo "Uso: ./scripts/ferma.sh [--pulisci]"; exit 2 ;;
esac

stop_port() {     # $1 porta, $2 nome
  local pids; pids=$(lsof -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null)
  if [[ -z "$pids" ]]; then echo "  $2 (:$1) era già spento"; return; fi
  kill $pids 2>/dev/null
  for _ in $(seq 1 40); do lsof -tiTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1 || break; sleep 1; done
  lsof -tiTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1 && echo "  $2 (:$1) NON si è fermato" || echo "  $2 (:$1) spento"
}

stop_port 5173 "frontend"
stop_port 8080 "backend"           # Spring ferma anche il container MySQL (profilo dev)
stop_port 8000 "servizio AI"
stop_port 8765 "visore di M2"
if [[ -x "$HOME/.lmstudio/bin/lms" ]] && curl -s -o /dev/null --max-time 2 http://localhost:1234/v1/models; then
  "$HOME/.lmstudio/bin/lms" server stop >/dev/null 2>&1 && echo "  server di LM Studio (:1234) spento"
fi
docker stop flowsync-mysql >/dev/null 2>&1 && echo "  MySQL fermato"

if $CLEAN; then
  read -r -p "Cancello il database (tutte le commesse, risorse, piani)? [s/N] " yes
  if [[ "$yes" == [sS]* ]]; then
    (cd code/backend && docker compose down -v >/dev/null 2>&1) && echo "  database cancellato"
    rm -f "${TMPDIR:-/tmp}/flowsync-demo/backend.mode"
  else
    echo "  database lasciato com'è"
  fi
fi
