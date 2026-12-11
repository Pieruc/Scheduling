#!/usr/bin/env bash
# Esempio da capo a fondo via API: crea una commessa con il suo grafo e la pianifica (3 piani + ATC/EDD).
# Serve con i servizi accesi (./scripts/demo.sh). Usa curl e jq.
#
#   ./scripts/esempio.sh            commessa C-201
#   ./scripts/esempio.sh C-202      un altro codice (ogni codice si crea una volta sola)
#
# La commessa: taglio (LASER) -> fresatura (CNC1 o CNC2) -> verniciatura (PAINT, durata NON inserita: la stima M1)
# -> collaudo (QC), scadenza giovedì della prossima settimana alle 17. Scrive nel database di sviluppo: la commessa
# resta, i piani restano da approvare. Per vederla nel frontend: Commesse -> C-201, oppure Piani.
set -euo pipefail

API="${API:-http://localhost:8080/api/v1}"
ORDER="${1:-C-201}"
TEXT="Pianifica la commessa $ORDER per la prossima settimana"

command -v jq >/dev/null || { echo "Serve jq (brew install jq)"; exit 1; }

# giovedì della prossima settimana, 17:00 ora di Roma
DUE=$(python3 -c '
import datetime as dt
d = dt.date.today(); mon = d + dt.timedelta(days=(7 - d.weekday()) % 7 or 7)
print((mon + dt.timedelta(days=3)).isoformat() + "T17:00:00+01:00")')

TOKEN=$(curl -sf -X POST "$API/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"pianificatore","password":"demo"}' | jq -r .accessToken) \
  || { echo "Login non riuscito: il backend è acceso? (./scripts/demo.sh --check)"; exit 1; }
auth=(-H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json')

echo "== 1. Commessa $ORDER (scadenza $DUE)"
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/orders" "${auth[@]}" -d "{
  \"id\":\"$ORDER\",\"customer\":\"Officine Esempio\",\"description\":\"Staffa di prova\",
  \"domainProfile\":\"FACTORY\",\"releaseDate\":null,\"dueDate\":\"$DUE\",\"priority\":2,\"weight\":1.0}")
case "$code" in
  201) echo "   creata" ;;
  409) echo "   esiste già: la ripianifico così com'è" ;;
  *)   echo "   errore $code nella creazione"; exit 1 ;;
esac
if [[ "$code" == 201 ]]; then
  curl -sf -o /dev/null -X PUT "$API/orders/$ORDER/process-graph" "${auth[@]}" -d '{
    "activities":[
      {"id":"T","name":"Taglio","requiredSkills":[],"modes":[{"resourceIds":["LASER"],"durationMin":90}]},
      {"id":"F","name":"Fresatura","requiredSkills":["CNC"],
       "modes":[{"resourceIds":["CNC1"],"durationMin":120},{"resourceIds":["CNC2"],"durationMin":140}]},
      {"id":"V","name":"Verniciatura","requiredSkills":["PAINT"],"modes":[{"resourceIds":["PAINT"],"durationMin":null}]},
      {"id":"C","name":"Collaudo","requiredSkills":[],"modes":[{"resourceIds":["QC"],"durationMin":45}]}],
    "precedences":[
      {"from":"T","to":"F","type":"FS","minLagMin":0,"maxLagMin":null},
      {"from":"F","to":"V","type":"FS","minLagMin":0,"maxLagMin":null},
      {"from":"V","to":"C","type":"FS","minLagMin":0,"maxLagMin":null}]}'
  echo "   grafo: Taglio -> Fresatura -> Verniciatura (durata da stimare) -> Collaudo"
fi

echo "== 2. Interpretazione: \"$TEXT\""
INTERP=$(curl -sf -X POST "$API/plan-requests/interpret" "${auth[@]}" -d "{\"text\":\"$TEXT\"}")
echo "$INTERP" | jq -r '"   periodo \(.horizonStart) -> \(.horizonEnd), commesse \(.orderIds|join(", ")), cursori \(.weights)"'
BODY=$(echo "$INTERP" | jq -c --arg t "$TEXT" '{text:$t,horizonStart,horizonEnd,orderIds,weights,answers:{}}')

echo "== 3. Richiesta al backend, che chiama il servizio AI (M1 + M2)"
REQ=$(curl -sf -X POST "$API/plan-requests" "${auth[@]}" -d "$BODY" | jq -r .id)
for _ in $(seq 1 60); do
  S=$(curl -sf "$API/plan-requests/$REQ" "${auth[@]}")
  [[ "$(echo "$S" | jq -r .status)" != PENDING ]] && break
  sleep 1
done
echo "$S" | jq -r '"   \(.id): \(.status) in \(.elapsedSeconds) s\(if .error then " — " + .error else "" end)"'
echo "$S" | jq -r '.plans[] | "   \(.id) \(.variant|.[0:8]) \(.solver|.[0:6]) fine \(.kpis.makespanMin) min, in ritardo \(.kpis.lateOrders), setup \(.kpis.totalSetupMin) min, \(.kpis.estimatedCost) €"'
echo "$S" | jq -r '.baselines[] | "   regola \(.solver): fine \(.kpis.makespanMin) min, in ritardo \(.kpis.lateOrders)"'

PLAN=$(echo "$S" | jq -r .recommendedPlanId)
echo "== 4. Gantt del piano consigliato ($PLAN), minuti di lavoro dall'inizio del periodo"
curl -sf "$API/plans/$PLAN/gantt" "${auth[@]}" | jq -r '.bars | sort_by(.start)[] |
  "   \(.activityId) su \(.resourceId): \(.start)–\(.end)" +
  (if .declaredMin == null and .estimate then "  ← stima M1 \(.estimate.value) min (\(.estimate.low)–\(.estimate.high))" else "" end)'
echo
echo "Nel frontend: http://localhost:5173/piani/richieste/$REQ   (approvazione dal Gantt)"
