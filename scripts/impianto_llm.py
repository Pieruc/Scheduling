#!/usr/bin/env python3
"""Carica un impianto descritto a parole: l'LLM locale lo legge, lo script controlla e lo carica via API.

    ./scripts/impianto_llm.py progetto/note/impianto_mobilificio.md              legge con l'LLM, controlla, carica
    ./scripts/impianto_llm.py progetto/note/impianto_mobilificio.md --dry-run    legge e controlla, non carica
    ./scripts/impianto_llm.py --da-json dati/impianti/impianto_mobilificio.json  carica un JSON già letto (senza LLM)

L'LLM (LM Studio, API compatibile OpenAI, anche via LM Link) trasforma il testo in un JSON con uno schema fisso:
competenze, calendari, risorse e commesse con le loro fasi. Non decide niente da solo: i controlli (riferimenti,
codici, durate, date) li fa lo script prima di toccare il backend, e se qualcosa non torna non carica niente. Il
JSON letto si salva in dati/impianti/ per rifare il caricamento senza LLM.

Si usa con il database vuoto (./scripts/demo.sh --vuoto): commesse e risorse con lo stesso codice esistenti danno errore.
Variabili: API (default http://localhost:8080/api/v1), LLM_BASE_URL (http://localhost:1234/v1),
LLM_MODEL (gemma-4-12b-it). Solo libreria standard.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # la repo (Scheduling/), sopra scripts/
API = os.environ.get("API", "http://localhost:8080/api/v1")
LLM = os.environ.get("LLM_BASE_URL", "http://localhost:1234/v1").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "gemma-4-12b-it")
ROME = "+01:00"                                  # dicembre–marzo; basta per le date dell'impianto di prova
CODE = re.compile(r"^[A-Za-z0-9._-]{1,30}$")
SKILL = re.compile(r"^[A-Z0-9_]{1,30}$")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")

S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}


def arr(items):
    return {"type": "array", "items": items}


def obj(props, required=None):
    return {"type": "object", "properties": props, "required": required or list(props), "additionalProperties": False}


PLANT_SCHEMA = obj({
    "skills": arr(obj({"code": S, "name": S})),
    "calendars": arr(obj({"name": S, "workDays": arr(I), "shifts": arr(obj({"start": S, "end": S})),
                          "holidays": arr(obj({"date": S, "name": S}))})),
    "resources": arr(obj({"id": S, "name": S, "type": {"type": "string", "enum": ["MACHINE", "PERSON", "TEAM", "ROOM"]},
                          "skills": arr(S), "calendar": S, "costPerHour": {"type": "number"}})),
    "orderIds": arr(S),
})
ORDER_SCHEMA = obj({
    "id": S, "customer": S, "description": S, "dueDate": {"type": ["string", "null"]},
    "releaseDate": {"type": ["string", "null"]}, "priority": {"type": "integer", "enum": [1, 2, 3]},
    "activities": arr(obj({"id": S, "name": S, "requiredSkills": arr(S),
                           "modes": arr(obj({"resourceId": S, "durationMin": {"type": ["integer", "null"]}}))})),
    "precedences": arr(obj({"from": S, "to": S})),
})

# Tutto in una chiamata un modello da 12B non ce la fa (16.000 token di ragionamento senza risposta, 10/12/2026):
# prima l'impianto, poi una chiamata per commessa, con le risorse già lette nel messaggio.
PLANT_SYSTEM = """Dalla descrizione di un impianto produttivo, scritta in italiano, estrai SOLO la parte fissa
dell'impianto, in un oggetto JSON con lo schema dato. Rispondi subito, senza ragionamenti lunghi.
- skills: le competenze citate. code in MAIUSCOLO senza spazi (es. "CNC", "LEVIGATURA"), name leggibile.
- calendars: uno per ogni orario di lavoro diverso. workDays: numeri dei giorni (1 = lunedì … 7 = domenica);
  shifts: intervalli "HH:MM"; holidays: date "AAAA-MM-GG" di chiusura (le stesse per ogni calendario).
- resources: ogni macchina, persona o squadra. id = il codice indicato nel testo (per una persona il cognome in
  maiuscolo se non c'è un codice); type MACHINE, PERSON o TEAM; skills = codici delle competenze che ha;
  calendar = name del calendario che usa; costPerHour in euro.
- orderIds: i codici delle commesse citate (solo i codici, le commesse le leggi dopo).
Usa solo informazioni del testo, non inventare niente."""

ORDER_SYSTEM = """Dalla descrizione di un impianto produttivo, scritta in italiano, estrai UNA commessa, quella indicata,
in un oggetto JSON con lo schema dato. Rispondi subito, senza ragionamenti lunghi.
- id = il codice della commessa; dueDate e releaseDate "AAAA-MM-GGTHH:MM" (ora italiana; se c'è solo il
  giorno usa le 17:00 per la consegna e le 08:00 per la disponibilità), null se non indicate. priority: 1 = alta,
  2 = media, 3 = bassa.
- activities: le fasi della commessa, id brevi in maiuscolo (es. "TAGLIO"), requiredSkills = codici delle competenze
  che servono (solo se il testo le lega a quella lavorazione o a quella macchina). modes: una voce per ogni risorsa
  che può fare la fase (resourceId = id preso dall'elenco delle risorse), con la sua durata in minuti; durationMin
  null se il testo dice che la durata non è nota o va stimata.
- precedences: le fasi in sequenza, ognuna dalla precedente alla successiva (from = id fase prima, to = id fase dopo).
Usa solo informazioni del testo, non inventare macchine, commesse o durate."""


def ask(system: str, user: str, schema: dict, name: str, label: str) -> dict:
    body = {"model": MODEL, "temperature": 0, "max_tokens": 12000,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}}
    req = urllib.request.Request(LLM + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        answer = json.load(r)
    content = answer["choices"][0]["message"].get("content") or ""
    usage = answer.get("usage", {})
    print(f"  {label}: {time.time() - t0:.0f} s, {usage.get('completion_tokens')} token"
          f" (ragionamento {usage.get('completion_tokens_details', {}).get('reasoning_tokens')})", flush=True)
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
    if not content:
        sys.exit(f"{label}: l'LLM non ha dato una risposta (token finiti nel ragionamento)")
    return json.loads(content)


def llm_read(text: str) -> dict:
    from concurrent.futures import ThreadPoolExecutor
    print(f"LLM {MODEL} su {LLM}: lettura della descrizione (qualche minuto)...", flush=True)
    plant = ask(PLANT_SYSTEM, "Descrizione dell'impianto:\n\n" + text, PLANT_SCHEMA, "impianto", "impianto")
    resources = "\n".join(f"- {r['id']}: {r['name']} (competenze: {', '.join(r['skills']) or 'nessuna'})"
                          for r in plant["resources"])
    skills = ", ".join(s["code"] for s in plant["skills"])

    def order(code: str) -> dict:
        user = (f"Commessa da estrarre: {code}\n\nRisorse dell'impianto (usa questi id):\n{resources}\n"
                f"Competenze: {skills}\n\nDescrizione dell'impianto:\n\n{text}")
        return ask(ORDER_SYSTEM, user, ORDER_SCHEMA, "commessa", f"commessa {code}")

    with ThreadPoolExecutor(max_workers=4) as pool:          # il server di LM Studio ne regge 4 in parallelo
        plant["orders"] = list(pool.map(order, plant.pop("orderIds")))
    return plant


def check(p: dict) -> list[str]:
    """Controlli prima di caricare: un errore qui e non si carica niente."""
    err = []
    skills = {s["code"] for s in p["skills"]}
    for s in p["skills"]:
        if not SKILL.match(s["code"]):
            err.append(f"competenza {s['code']!r}: codice non valido (maiuscole, cifre, _)")
    cals = {c["name"] for c in p["calendars"]}
    for c in p["calendars"]:
        if not c["workDays"] or any(d not in range(1, 8) for d in c["workDays"]):
            err.append(f"calendario {c['name']!r}: giorni lavorativi {c['workDays']}")
        for sh in c["shifts"]:
            if not (TIME.match(sh["start"]) and TIME.match(sh["end"]) and sh["start"] < sh["end"]):
                err.append(f"calendario {c['name']!r}: turno {sh}")
        for h in c["holidays"]:
            try:
                dt.date.fromisoformat(h["date"])
            except ValueError:
                err.append(f"calendario {c['name']!r}: festività {h['date']!r}")
    res = {}
    for r in p["resources"]:
        res[r["id"]] = r
        if not CODE.match(r["id"]):
            err.append(f"risorsa {r['id']!r}: codice non valido")
        if r["calendar"] not in cals:
            err.append(f"risorsa {r['id']}: calendario {r['calendar']!r} inesistente")
        for s in r["skills"]:
            if s not in skills:
                err.append(f"risorsa {r['id']}: competenza {s!r} inesistente")
        if r["costPerHour"] < 0:
            err.append(f"risorsa {r['id']}: costo negativo")
    for o in p["orders"]:
        if not CODE.match(o["id"]):
            err.append(f"commessa {o['id']!r}: codice non valido")
        for f in ("dueDate", "releaseDate"):
            if o[f] is not None and not DATETIME.match(o[f]):
                err.append(f"commessa {o['id']}: {f} {o[f]!r} non è AAAA-MM-GGTHH:MM")
        ids = [a["id"] for a in o["activities"]]
        if len(ids) != len(set(ids)):
            err.append(f"commessa {o['id']}: fasi con lo stesso id {ids}")
        for a in o["activities"]:
            if not CODE.match(a["id"]):
                err.append(f"commessa {o['id']}, fase {a['id']!r}: id non valido")
            if not a["modes"]:
                err.append(f"commessa {o['id']}, fase {a['id']}: nessuna risorsa")
            for s in a["requiredSkills"]:
                if s not in skills:
                    err.append(f"commessa {o['id']}, fase {a['id']}: competenza {s!r} inesistente")
            for m in a["modes"]:
                r = res.get(m["resourceId"])
                if r is None:
                    err.append(f"commessa {o['id']}, fase {a['id']}: risorsa {m['resourceId']!r} inesistente")
                elif not set(a["requiredSkills"]) <= set(r["skills"]):
                    err.append(f"commessa {o['id']}, fase {a['id']}: {r['id']} non ha {a['requiredSkills']}")
                if m["durationMin"] is not None and m["durationMin"] <= 0:
                    err.append(f"commessa {o['id']}, fase {a['id']}: durata {m['durationMin']}")
        for pr in o["precedences"]:
            if pr["from"] not in ids or pr["to"] not in ids:
                err.append(f"commessa {o['id']}: precedenza {pr['from']} -> {pr['to']} su fasi inesistenti")
    return err


def show(p: dict) -> None:
    print(f"\nCompetenze: {', '.join(s['code'] for s in p['skills'])}")
    for c in p["calendars"]:
        turni = ", ".join(f"{s['start']}-{s['end']}" for s in c["shifts"])
        print(f"Calendario «{c['name']}»: giorni {c['workDays']}, turni {turni}, "
              f"chiusure {', '.join(h['date'] for h in c['holidays']) or '-'}")
    print("Risorse:")
    for r in p["resources"]:
        print(f"  {r['id']:<10} {r['type']:<8} {r['costPerHour']:>5} €/h  {r['calendar']:<20} {', '.join(r['skills']) or '-'}"
              f"  ({r['name']})")
    print("Commesse:")
    for o in p["orders"]:
        print(f"  {o['id']} {o['description']} per {o['customer']}: consegna {o['dueDate']}, priorità {o['priority']}"
              + (f", disponibile da {o['releaseDate']}" if o["releaseDate"] else ""))
        for a in o["activities"]:
            modi = " | ".join(f"{m['resourceId']} {m['durationMin'] if m['durationMin'] is not None else '?'}"
                              for m in a["modes"])
            print(f"      {a['id']:<12} {modi}" + (f"   [serve {', '.join(a['requiredSkills'])}]" if a["requiredSkills"] else ""))
        seq = [a["id"] for a in o["activities"]]
        chain = [pr["from"] for pr in o["precedences"]][:1] + [pr["to"] for pr in o["precedences"]]
        if chain != seq:
            print(f"      precedenze: {', '.join(pr['from'] + '->' + pr['to'] for pr in o['precedences'])}")


def api(method: str, path: str, token: str | None, body=None):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path}: {e.code} {e.read().decode()[:600]}")


def load(p: dict) -> None:
    admin = api("POST", "/auth/login", None, {"username": "amministratore", "password": "demo"})["accessToken"]
    planner = api("POST", "/auth/login", None, {"username": "pianificatore", "password": "demo"})["accessToken"]
    print("\nCaricamento:")
    for s in p["skills"]:
        api("POST", "/skills", admin, s)
    print(f"  {len(p['skills'])} competenze")
    cal_id = {}
    for c in p["calendars"]:
        r = api("POST", "/calendars", admin, {"name": c["name"], "workDays": c["workDays"], "shifts": c["shifts"],
                                               "holidays": c["holidays"]})
        cal_id[c["name"]] = r["id"]
    print(f"  {len(p['calendars'])} calendari")
    for r in p["resources"]:
        api("POST", "/resources", admin, {"id": r["id"], "name": r["name"], "type": r["type"], "capacity": 1,
                                          "skills": r["skills"], "calendarId": cal_id[r["calendar"]],
                                          "costPerHour": r["costPerHour"], "unavailability": []})
    print(f"  {len(p['resources'])} risorse")
    for o in p["orders"]:
        api("POST", "/orders", planner, {
            "id": o["id"], "customer": o["customer"], "description": o["description"], "domainProfile": "FACTORY",
            "releaseDate": o["releaseDate"] + ":00" + ROME if o["releaseDate"] else None,
            "dueDate": o["dueDate"] + ":00" + ROME if o["dueDate"] else None,
            "priority": o["priority"], "weight": {1: 3.0, 2: 2.0, 3: 1.0}[o["priority"]]})
        api("PUT", f"/orders/{o['id']}/process-graph", planner, {
            "activities": [{"id": a["id"], "name": a["name"], "requiredSkills": a["requiredSkills"],
                            "modes": [{"resourceIds": [m["resourceId"]], "durationMin": m["durationMin"]} for m in a["modes"]]}
                           for a in o["activities"]],
            "precedences": [{"from": pr["from"], "to": pr["to"], "type": "FS", "minLagMin": 0, "maxLagMin": None}
                            for pr in o["precedences"]]})
    print(f"  {len(p['orders'])} commesse con il loro grafo")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("descrizione", nargs="?", type=Path, help="testo dell'impianto (markdown o txt)")
    ap.add_argument("--da-json", type=Path, help="JSON già letto dall'LLM: niente LLM")
    ap.add_argument("--dry-run", action="store_true", help="legge e controlla, non carica")
    a = ap.parse_args()
    if a.da_json:
        plant = json.loads(a.da_json.read_text(encoding="utf-8"))
    elif a.descrizione:
        text = a.descrizione.read_text(encoding="utf-8")
        text = text.split("\n---\n", 1)[-1] if "\n---\n" in text else text     # solo la descrizione, non l'intestazione
        plant = llm_read(text)
        out = ROOT / "dati" / "impianti" / (a.descrizione.stem + ".json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(plant, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  JSON salvato in {out.relative_to(ROOT)}")
    else:
        ap.error("serve la descrizione oppure --da-json")
    show(plant)
    problems = check(plant)
    if problems:
        print("\nNON caricato: l'LLM ha prodotto dati che non tornano:")
        for pr in problems:
            print("  - " + pr)
        sys.exit(1)
    print("\nControlli superati.")
    if not a.dry_run:
        load(plant)
        print("\nFatto. Nel frontend: Commesse e Configurazione; per pianificare, Nuova pianificazione.")


if __name__ == "__main__":
    main()
