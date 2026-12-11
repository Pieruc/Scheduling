"""Percorso della demo via API: richiesta -> 3 piani -> approvazione -> guasto -> ripianificazione -> approvazione.

Uso (backend su :8080 e servizio AI su :8000, per esempio avviati con ./scripts/demo.sh):

    python3 scripts/demo_e2e.py                 # guasto su WELD1 fino al lunedì del periodo alle 17
    RES=CNC1 TO= python3 scripts/demo_e2e.py    # guasto su CNC1 fino a nuovo avviso (TO vuoto)

ATTENZIONE: scrive nel database di sviluppo. Approva piani (le commesse non sono più aperte) e la ripianificazione
approvata lascia il fermo della risorsa. Dopo averlo lanciato, prima della demo il DB va ricreato.
Non usare una risorsa che è l'unica per le sue attività (LASER, QC, PAINT, PRESS): senza fine del guasto la
ripianificazione fallisce, con una fine i piani li firma spesso una regola.
"""
import json, os, sys, time, urllib.request, urllib.error

BASE = "http://localhost:8080/api/v1"
TEXT = ("Pianifica le commesse C-101, C-102, C-103, C-105, C-106, C-107, C-108, C-109 e C-110 "
        "per la prossima settimana.")


def call(method, path, body=None, token=None, ok=(200, 201, 202)):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        print(f"!! {method} {path} -> {e.code}: {raw[:600]!r}")
        if e.code not in ok:
            raise SystemExit(1)
        return e.code, json.loads(raw)


def login(user):
    return call("POST", "/auth/login", {"username": user, "password": "demo"})[1]["accessToken"]


def wait(rid, tok):
    for _ in range(120):
        r = call("GET", f"/plan-requests/{rid}", token=tok)[1]
        if r["status"] != "PENDING":
            return r
        time.sleep(1)
    raise SystemExit("timeout")


def show(r):
    print(f"{r['id']} {r['status']} rescheduleOf={r.get('rescheduleOf')} event={r.get('event')} "
          f"err={r.get('error')} t={r.get('elapsedSeconds')}")
    for p in r["plans"]:
        k = p["kpis"] or {}
        print(f"  {p['id']:<10} {p['variant']:<9} {p['status']:<10} {p['solver']:<7} "
              f"mk={k.get('makespanMin')} tard={k.get('totalTardinessMin')} late={k.get('lateOrders')} "
              f"setup={k.get('totalSetupMin')} cost={k.get('estimatedCost')}")
    for b in r.get("baselines") or []:
        k = b["kpis"] or {}
        print(f"  {b['solver']:<10} mk={k.get('makespanMin')} tard={k.get('totalTardinessMin')} "
              f"late={k.get('lateOrders')} setup={k.get('totalSetupMin')} cost={k.get('estimatedCost')}")


pl = login("pianificatore")
interp = call("POST", "/plan-requests/interpret", {"text": TEXT}, pl)[1]
print("interpret:", interp["horizonStart"], interp["horizonEnd"], interp["orderIds"], interp["weights"],
      "missing:", interp.get("missingData"))
body = {"text": TEXT, "horizonStart": interp["horizonStart"], "horizonEnd": interp["horizonEnd"],
        "orderIds": interp["orderIds"], "weights": interp["weights"], "answers": {}}
rid = call("POST", "/plan-requests", body, pl)[1]["id"]
r1 = wait(rid, pl)
show(r1)
assert r1["status"] == "COMPLETED", r1
pid = r1["recommendedPlanId"]
call("POST", f"/plans/{pid}/decisions", {"decision": "APPROVE"}, pl)
r1 = call("GET", f"/plan-requests/{rid}", token=pl)[1]
show(r1)

# guasto: la risorsa della prima barra del Gantt
g = call("GET", f"/plans/{pid}/gantt", token=pl)[1]
bars = sorted(g["bars"], key=lambda b: b["start"])
res_wanted = os.environ.get("RES", "WELD1")
bar = next((b for b in bars if b["resourceId"] == res_wanted), None)
if bar is None:
    raise SystemExit(f"{res_wanted} non compare nel piano {pid}")
res = bar["resourceId"]
print("guasto su", res, "attività", bar["activityId"])
op = login("operatore")
status, inc = call("POST", "/incidents", {"kind": "BREAKDOWN", "resourceId": res, "planId": pid,
                                          "activityId": bar["activityId"], "note": "Non si accende"},
                   op, ok=(201, 403, 422))
print("incident:", status, inc)
alerts = call("GET", "/alerts", token=pl)[1]
alert = next((a for a in alerts if a.get("type") == "INCIDENT" and (a.get("link") or {}).get("planId") == pid),
             None)
print("alert:", json.dumps(alert, ensure_ascii=False))
event = (alert or {}).get("event") or {"type": "RESOURCE_DOWN", "resourceId": res,
                                        "from": interp["horizonStart"], "to": None}
# fine del guasto: TO esplicito, vuoto = fino a nuovo avviso; di default il primo giorno del periodo alle 17
to = os.environ.get("TO", interp["horizonStart"][:10] + "T17:00:00+01:00")
event = dict(event, to=to or None)
rb = {"event": event, "freezeBefore": event.get("from"), "scope": "MINIMAL", "note": "prova e2e"}
if alert:
    rb["alertId"] = alert["id"]
rid2 = call("POST", f"/plans/{pid}/reschedule", rb, pl)[1]["id"]
r2 = wait(rid2, pl)
show(r2)
assert r2["status"] == "COMPLETED", r2
used = {b["resourceId"] for p in r2["plans"] for b in call("GET", f"/plans/{p['id']}/gantt", token=pl)[1]["bars"]
        if b["start"] >= 0}
pid2 = r2["recommendedPlanId"]
g2 = call("GET", f"/plans/{pid2}/gantt", token=pl)[1]
down = [u for r in g2["resources"] if r["id"] == res for u in r["unavailable"]]
print("indisponibilità di", res, "nel nuovo Gantt:", down)
clash = [b for b in g2["bars"] if b["resourceId"] == res and any(b["end"] > u["start"] and b["start"] < u["end"]
                                                                   for u in down)]
print("barre sulla risorsa guasta durante il guasto:", clash)
call("POST", f"/plans/{pid2}/decisions", {"decision": "APPROVE"}, pl)
r1 = call("GET", f"/plan-requests/{rid}", token=pl)[1]
r2 = call("GET", f"/plan-requests/{rid2}", token=pl)[1]
show(r1)
show(r2)
alerts = call("GET", "/alerts", token=pl)[1]
print("alert ancora aperto:", any(a["id"] == (alert or {}).get("id") for a in alerts))
old = next(p for p in r1["plans"] if p["id"] == pid)
new = next(p for p in r2["plans"] if p["id"] == pid2)
assert old["status"] == "SUPERSEDED", old["status"]
assert new["status"] == "APPROVED", new["status"]
assert not clash
print("OK")
