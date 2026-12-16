#!/usr/bin/env bash
# Avvio della demo di FlowSync: Docker e MySQL, servizio AI con M1 e M2 (8000), backend (8080), frontend (5173).
# Ogni avvio ricrea il database da capo: ferma il backend, cancella il container MySQL con il suo volume
# (docker compose down -v) e lo riavvia vuoto; il backend riapplica migrazioni e seed, quindi lo scenario della demo
# (seed V106) cade sempre nella "prossima settimana" e non restano piani, fermi o richieste di prove precedenti.
# Poi avvia solo quello che non risponde già e controlla che tutto funzioni davvero (login, modello caricato).
#
#   ./scripts/demo.sh                 database da capo, avvia e controlla (richiesta letta con le regole)
#   ./scripts/demo.sh --llm           in più l'LLM locale che legge la richiesta (LM Studio, anche via LM Link)
#   ./scripts/demo.sh --vuoto         database senza impianto (solo utenti e profili): l'impianto si carica dopo via API,
#                             per esempio con ./scripts/impianto_llm.py
#   ./scripts/demo.sh --tieni-db      NON ricrea il database: per riavviare un servizio caduto durante la demo
#                             senza perdere il piano approvato e le segnalazioni
#   ./scripts/demo.sh --check         controlla soltanto, non avvia e non cancella niente (con --llm controlla anche l'LLM)
#   Le opzioni si combinano: ./scripts/demo.sh --vuoto --llm, ./scripts/demo.sh --llm --tieni-db
#
# Con --llm: server di LM Studio su :1234 (lo avvia con "lms server start"), modello LLM_MODEL (default
# gemma-4-12b-it) e backend avviato con LLM_ENABLED=true. Con --tieni-db, se il backend acceso l'aveva avviato questo
# script nell'altro modo, lo riavvia; se l'avevi avviato tu, lo dice e non lo tocca. Senza --tieni-db il backend acceso
# viene sempre fermato, perché il database gli sparisce sotto.
#
# I log dei servizi avviati da qui sono in $LOGS (vedi sotto). I servizi restano accesi dopo la fine dello script.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"     # la repo (Scheduling/), sopra scripts/
AI="$ROOT/code/ai"
BACKEND="$ROOT/code/backend"
FRONTEND="$ROOT/code/frontend"
MODEL_ID="m2-lgbm-1.0.0"
MODEL_DIR="$ROOT/dati/modelli/pubblicati/$MODEL_ID"
CONTEXT_ID="m1-context-2.0.0"
CONTEXT_DIR="$ROOT/dati/modelli/m1-context"   # M1, versionato in git (decisione X13)
LOGS="${TMPDIR:-/tmp}/flowsync-demo"
CHECK_ONLY=false
WITH_LLM=false
EMPTY=false
KEEP_DB=false
for arg in "$@"; do
  case "$arg" in
    --check)    CHECK_ONLY=true ;;
    --llm)      WITH_LLM=true ;;
    --vuoto)    EMPTY=true ;;
    --tieni-db) KEEP_DB=true ;;
    *) echo "Opzione sconosciuta: $arg (usa --check, --llm, --vuoto, --tieni-db)"; exit 2 ;;
  esac
done
RESET_DB=true
{ $CHECK_ONLY || $KEEP_DB; } && RESET_DB=false
LLM_MODEL="${LLM_MODEL:-gemma-4-12b-it}"
LMS="${LMS:-$HOME/.lmstudio/bin/lms}"
MODE_FILE="$LOGS/backend.mode"    # come scripts/demo.sh ha avviato il backend: "llm" o "regole"
mkdir -p "$LOGS"

ok()   { printf '  \033[32mOK\033[0m    %s\n' "$*"; }
warn() { printf '  \033[33mATTENZIONE\033[0m %s\n' "$*"; }
fail() { printf '  \033[31mERRORE\033[0m %s\n' "$*"; FAILED=1; }
FAILED=0

# aspetta finché il comando $2.. riesce, al massimo $1 secondi
wait_for() {
  local secs=$1; shift
  for ((i = 0; i < secs; i++)); do
    "$@" >/dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}

http_code() { curl -s -o /dev/null -w '%{http_code}' --max-time 3 "$1"; }
answers() { local c; c=$(http_code "$1"); [[ "$c" != "000" ]]; }

db_password() {
  local p
  p=$(grep -E '^DB_PASSWORD=' "$BACKEND/.env" 2>/dev/null | cut -d= -f2-)
  echo "${p:-flowsync}"
}
sql() { docker exec flowsync-mysql mysql -uflowsync -p"$(db_password)" flowsync -N -B -e "$1" 2>/dev/null; }

echo "== 1. Docker e MySQL"
if ! docker ps >/dev/null 2>&1; then
  if $CHECK_ONLY; then fail "Docker non risponde (avvia OrbStack)"; else
    echo "  Docker non risponde: avvio OrbStack"
    open -a OrbStack
    wait_for 90 docker ps || fail "Docker non risponde dopo 90 s"
  fi
fi
if $RESET_DB && docker ps >/dev/null 2>&1; then
  echo "  database da capo (per tenerlo: --tieni-db)"
  if lsof -tiTCP:8080 -sTCP:LISTEN >/dev/null 2>&1; then
    echo "  fermo il backend acceso: il database gli sparirebbe sotto"
    kill $(lsof -tiTCP:8080 -sTCP:LISTEN) 2>/dev/null
    wait_for 60 bash -c '! lsof -tiTCP:8080 -sTCP:LISTEN' || fail "il backend non si ferma (porta 8080)"
    rm -f "$MODE_FILE"
  fi
  # down -v cancella container e volume; up --wait lo ricrea vuoto e aspetta che MySQL sia healthy.
  # Migrazioni e seed li applica Flyway all'avvio del backend, qui sotto.
  if (cd "$BACKEND" && docker compose down -v >/dev/null 2>&1 && docker compose up -d --wait >/dev/null 2>&1); then
    ok "database cancellato e MySQL ripartito vuoto"
  else
    fail "non riesco a ricreare il database (cd code/backend && docker compose down -v && docker compose up -d)"
  fi
fi
if docker ps >/dev/null 2>&1; then
  if docker ps -a --format '{{.Names}}' | grep -qx flowsync-mysql; then
    if [[ "$(docker inspect -f '{{.State.Running}}' flowsync-mysql)" != "true" ]]; then
      if $CHECK_ONLY; then fail "il container flowsync-mysql è fermo"; else
        echo "  avvio il container flowsync-mysql (stesso volume, nessun dato perso)"
        docker start flowsync-mysql >/dev/null
      fi
    fi
    if wait_for 60 bash -c '[[ "$(docker inspect -f "{{.State.Health.Status}}" flowsync-mysql)" == healthy ]]'; then
      ok "MySQL pronto"
    else
      fail "MySQL non è healthy"
    fi
  else
    warn "il container flowsync-mysql non esiste: lo crea il backend al primo avvio (profilo dev)"
  fi
fi

echo "== 2. Servizio AI (porta 8000)"
if ! answers http://localhost:8000/health && ! $CHECK_ONLY; then
  echo "  avvio uvicorn, log in $LOGS/ai.log"
  (cd "$AI" && FLOWSYNC_CONTEXT_MODEL="$CONTEXT_DIR" FLOWSYNC_POLICY_MODEL="$MODEL_DIR" nohup .venv/bin/python -m uvicorn dispatcher.service:app \
     --port 8000 >"$LOGS/ai.log" 2>&1 </dev/null &) >/dev/null 2>&1
  wait_for 60 answers http://localhost:8000/health
fi
health=$(curl -s --max-time 3 http://localhost:8000/health)
if [[ "$health" == *"\"$MODEL_ID\""* && "$health" == *"\"$CONTEXT_ID\""* ]]; then ok "/health carica $CONTEXT_ID (M1) e $MODEL_ID (M2)"
elif [[ "$health" == *"\"$MODEL_ID\""* ]]; then warn "/health carica $MODEL_ID ma non M1: durate mancanti con la stima di default (riavvia il servizio AI)"
elif [[ -n "$health" ]]; then fail "/health risponde ma non carica $MODEL_ID: $health"
else fail "il servizio AI non risponde"; fi

if $WITH_LLM; then
  echo "== 2b. LLM locale (LM Studio, porta 1234)"
  if [[ ! -x "$LMS" ]]; then fail "manca la riga di comando di LM Studio ($LMS)"
  else
    # lms scrive lo stato su stderr
    "$LMS" link status 2>&1 | grep -q "Status: connected" \
      && ok "LM Link: un computer collegato" \
      || warn "LM Link: nessun computer collegato (va bene solo se il modello è su questo Mac)"
    if ! answers http://localhost:1234/v1/models && ! $CHECK_ONLY; then
      "$LMS" server start >/dev/null 2>&1
      wait_for 30 answers http://localhost:1234/v1/models
    fi
    models=$(curl -s --max-time 10 http://localhost:1234/v1/models)
    if [[ "$models" == *"\"$LLM_MODEL\""* ]]; then ok "LM Studio offre $LLM_MODEL"
    elif [[ -n "$models" ]]; then fail "LM Studio non offre $LLM_MODEL (scegline uno con LLM_MODEL=...): $(echo "$models" | grep -o '"id": *"[^"]*"' | cut -d'"' -f4 | tr '\n' ' ')"
    else fail "il server di LM Studio non risponde (lms server start)"; fi
  fi
fi

echo "== 3. Backend (porta 8080)"
want=regole; $WITH_LLM && want=llm
$EMPTY && want="$want+vuoto"
# il seed V100 dice che dati ha il database: l'officina della demo (db/seed) o nessun impianto (db/seed-vuoto)
seed=$(sql "SELECT description FROM flyway_schema_history WHERE version = '100'")
if [[ -n "$seed" ]]; then
  have_empty=false; [[ "$seed" == *utenti* ]] && have_empty=true
  if [[ "$have_empty" != "$EMPTY" ]]; then
    if $EMPTY; then fail "il database contiene l'officina della demo, non quello vuoto"
    else fail "il database è quello vuoto (--vuoto), non l'officina della demo"; fi
    echo "         per cambiare rilancia ./scripts/demo.sh senza --tieni-db: ricrea il database (cancella tutti i dati)"
    exit 1
  fi
fi
PROFILES=dev; $EMPTY && PROFILES=dev,vuoto
if answers http://localhost:8080/api/v1/auth/me && ! $CHECK_ONLY; then
  have=$(cat "$MODE_FILE" 2>/dev/null || echo "")
  if [[ -n "$have" && "$have" != "$want" ]]; then
    echo "  il backend era acceso in modalità «${have}»: lo riavvio in modalità «${want}»"
    kill $(lsof -tiTCP:8080 -sTCP:LISTEN) 2>/dev/null
    wait_for 60 bash -c '! curl -s -o /dev/null --max-time 2 http://localhost:8080/api/v1/auth/me'
    sleep 2
  elif [[ -z "$have" && "$want" == llm ]]; then
    warn "il backend è acceso ma non l'ha avviato questo script: l'LLM funziona solo se l'hai avviato con LLM_ENABLED=true"
  fi
fi
if ! answers http://localhost:8080/api/v1/auth/me && ! $CHECK_ONLY; then
  echo "  avvio Spring Boot (profilo dev, richiesta letta con: ${want}), log in $LOGS/backend.log"
  docker start flowsync-mysql >/dev/null 2>&1    # fermando il backend Spring ferma anche MySQL
  if $WITH_LLM; then
    (cd "$BACKEND" && LLM_ENABLED=true LLM_MODEL="$LLM_MODEL" nohup mvn -q spring-boot:run -Pdev \
      -Dspring-boot.run.profiles="$PROFILES" \
      >"$LOGS/backend.log" 2>&1 </dev/null &) >/dev/null 2>&1
  else
    (cd "$BACKEND" && LLM_ENABLED=false nohup mvn -q spring-boot:run -Pdev -Dspring-boot.run.profiles="$PROFILES" \
      >"$LOGS/backend.log" 2>&1 </dev/null &) >/dev/null 2>&1
  fi
  echo "$want" > "$MODE_FILE"
  wait_for 180 answers http://localhost:8080/api/v1/auth/me
fi
# una porta aperta non basta: con MySQL fermo il backend risponde 401 ma il login dà 500
login=$(curl -s --max-time 10 -X POST http://localhost:8080/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"pianificatore","password":"demo"}')
if [[ "$login" == *accessToken* ]]; then ok "login di pianificatore riuscito"
elif [[ -n "$login" ]]; then fail "il backend risponde ma il login non riesce (database?): ${login:0:200}"
else fail "il backend non risponde"; fi

echo "== 4. Frontend (porta 5173)"
if ! answers http://localhost:5173/ && ! $CHECK_ONLY; then
  echo "  avvio Vite col backend vero, log in $LOGS/frontend.log"
  (cd "$FRONTEND" && VITE_USE_MOCKS=false nohup npm run dev -- --port 5173 --strictPort >"$LOGS/frontend.log" 2>&1 </dev/null &) >/dev/null 2>&1
  wait_for 60 answers http://localhost:5173/
fi
[[ "$(http_code http://localhost:5173/)" == 200 ]] && ok "frontend su http://localhost:5173" || fail "il frontend non risponde"

echo "== 5. Database della demo"
if $EMPTY; then
  n=$(sql "SELECT COUNT(*) FROM resource"); o=$(sql "SELECT COUNT(*) FROM work_order")
  ok "database senza officina della demo: ${n:-?} risorse e ${o:-?} commesse caricate"
else
installed=$(sql "SELECT DATE(installed_on) FROM flyway_schema_history WHERE version = '106'")
if [[ -z "$installed" ]]; then
  warn "seed V106 non ancora applicato (o database non raggiungibile)"
else
  # stessa regola di V106: il lunedì dopo il giorno in cui il seed è stato applicato (se è lunedì, quello dopo)
  read -r seed_mon demo_mon < <(python3 - "$installed" <<'EOF'
import sys, datetime as dt
def next_monday(d):
    return d + dt.timedelta(days=(7 - d.weekday()) % 7 or 7)
print(next_monday(dt.date.fromisoformat(sys.argv[1])), next_monday(dt.date.today()))
EOF
)
  if [[ "$seed_mon" == "$demo_mon" ]]; then
    ok "lo scenario cade nella prossima settimana (da lunedì $seed_mon)"
  else
    fail "lo scenario parte da lunedì $seed_mon, la \"prossima settimana\" di oggi parte da $demo_mon: il DB va ricreato"
    echo "         rilancia ./scripts/demo.sh senza --tieni-db: ricrea il database (cancella tutti i dati di sviluppo)"
  fi
  extra=$(sql "SELECT COUNT(*) FROM unavailability WHERE planning_request_id IS NOT NULL")
  approved=$(sql "SELECT COUNT(*) FROM plan WHERE status IN ('APPROVED','EXECUTING')")
  requests=$(sql "SELECT COUNT(*) FROM planning_request")
  [[ "${extra:-0}" != 0 ]] && warn "$extra fermi creati da ripianificazioni: cambiano i numeri attesi della demo"
  [[ "${approved:-0}" != 0 ]] && warn "$approved piani approvati: le loro commesse non sono più tra quelle aperte"
  [[ "${requests:-0}" != 0 ]] && echo "  (nel DB ci sono già $requests richieste di pianificazione)"
fi
fi

echo
if [[ $FAILED == 0 ]]; then
  echo "Tutto pronto: http://localhost:5173 (pianificatore / demo)"
  $WITH_LLM && echo "La richiesta la legge $LLM_MODEL: «Interpreta» può impiegare 20-60 secondi."
else echo "Qualcosa non va: vedi sopra e i log in $LOGS"; exit 1; fi
