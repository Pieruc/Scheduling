"""AI Inference Service (contratto B di CONTRATTI_API.md): ``/optimize``, ``/validate``, ``/health``.

Adattatore HTTP sottile sopra le parti già testate della libreria: schema e validazione,
Dispatcher, regole EDD e ATC, obiettivo composto, portafoglio (``portfolio.py``).

Policy M2. Se la variabile ``FLOWSYNC_POLICY_MODEL`` indica la cartella di un modello pubblicato
(``python -m m2.ranker publish``), il servizio la carica all'avvio con la funzione scritta nel campo
``loader`` del suo ``meta.json``: così questo pacchetto non importa ``m2`` (decisione K1). Poi
``/optimize`` restituisce il piano più economico, secondo gli ``objective_weights`` della
richiesta, tra quelli della policy e quelli di EDD e ATC (decisione P5):

- vince la policy: ``status = OK``, ``solver = POLICY``, ``model_versions.policy`` = versione;
- vince una regola: ``status = OK``, ``solver = ATC`` o ``EDD``, con un warning;
- la policy va in errore: piano della regola migliore con ``status = FALLBACK``
  (``fallback_reason = ERROR``).

``confidence`` resta nullo e ``options.min_confidence`` non si applica: la confidenza della policy
non predice la qualità del piano (decisione P6). Senza policy caricata ``/optimize`` risponde con il
piano della regola migliore e ``status = FALLBACK`` (``fallback_reason = ERROR``).

Le durate mancanti (``duration_min`` nullo) sono stimate con la media degli altri modi della stessa
attività, o con un valore di default, e compaiono in ``context_adjustments`` con
``source = DEFAULT_ESTIMATE`` (non è una stima di M1).

``options.solver`` (``ATC`` o ``EDD``) è un'estensione del contratto B: chiede esplicitamente una
regola. Il backend la usa per il confronto con le baseline che il contratto A.4 mostra accanto ai
tre piani.

Avvio in locale (da ``code/ai``):  ``uvicorn dispatcher.service:app --port 8000``, con
``FLOWSYNC_POLICY_MODEL=<cartella pubblicata>`` davanti per usare la policy.
Se la variabile ``FLOWSYNC_AI_SERVICE_KEY`` è impostata, ogni chiamata deve portare l'header
``X-Service-Key`` con lo stesso valore (contratto B: chiave condivisa tra servizi).
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import logging
import os
from collections import OrderedDict
from pathlib import Path
from statistics import mean
from time import perf_counter
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import portfolio
from .plan import PlanResult
from .portfolio import ATC_K_VALUES  # noqa: F401  (usato da m2.evaluate e dai test)
from .rules import make_atc, solve_edd
from .simulator import run
from .schema import SPEC_VERSION, Activity, Instance, Job, Mode, Precedence, Resource, SetupTime, Source
from .validation import validate_instance

DEFAULT_DURATION_MIN = 60
CACHE_SIZE = 128
POLICY_ENV = "FLOWSYNC_POLICY_MODEL"
# quota di time_limit_ms oltre la quale non si calcolano altri piani della policy (portafoglio)
POLICY_TIME_SHARE = 0.5

log = logging.getLogger("flowsync.ai")


# ---------------------------------------------------------------- ProblemSpec (contratto B.1)

class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Horizon(_Model):
    start: str
    length_min: int = Field(gt=0)


class FixedAssignment(_Model):
    activity_id: str
    resource_ids: list[str]
    start_min: int = Field(ge=0)
    end_min: int = Field(ge=0)


class Options(_Model):
    time_limit_ms: int = Field(5000, gt=0)
    allow_fallback: bool = True
    fallback_chain: list[str] = ["ATC", "EDD"]
    min_confidence: float = 0.6
    seed: int | None = None
    # Estensione del contratto B: forza una regola (baseline ATC / EDD del contratto A.4)
    solver: Literal["ATC", "EDD"] | None = None


class ProblemSpec(_Model):
    spec_version: str = SPEC_VERSION
    request_id: str | None = None
    domain_profile: str | None = None
    mode: str | None = None                      # campo storico (NORMAL / SHADOW), ignorato
    horizon: Horizon
    objective_weights: dict[str, float] | None = None
    resources: list[Resource]
    jobs: list[Job]
    activities: list[Activity]
    precedences: list[Precedence] = []
    setup_times: list[SetupTime] = []
    fixed_assignments: list[FixedAssignment] = []
    options: Options = Options()


class ServiceError(Exception):
    """Errore che diventa un problema RFC 7807 (contratto, §0)."""

    def __init__(self, status: int, title: str, detail: str, errors: list[dict[str, str]] | None = None):
        super().__init__(detail)
        self.status, self.title, self.detail, self.errors = status, title, detail, errors or []


def _problem(status: int, title: str, detail: str, instance: str,
             errors: list[dict[str, str]] | None = None) -> JSONResponse:
    body: dict[str, Any] = {"type": f"https://flowsync.local/errors/{title.lower().replace(' ', '-')}",
                            "title": title, "status": status, "detail": detail, "instance": instance}
    if errors:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


# ---------------------------------------------------------------- conversione e controlli

def to_instance(spec: ProblemSpec) -> tuple[Instance, list[dict[str, Any]]]:
    """ProblemSpec -> istanza della libreria, con le durate mancanti già stimate.

    Restituisce anche le ``context_adjustments`` (una per ogni durata stimata).
    """
    adjustments: list[dict[str, Any]] = []
    activities: list[Activity] = []
    for act in spec.activities:
        known = [m.duration_min for m in act.modes if m.duration_min is not None]
        guess = round(mean(known)) if known else DEFAULT_DURATION_MIN
        modes: list[Mode] = []
        for idx, mode in enumerate(act.modes):
            if mode.duration_min is None:
                adjustments.append({"activity_id": act.id, "mode_index": idx, "field": "duration_min",
                                    "value": guess, "source": "DEFAULT_ESTIMATE", "uncertainty": None})
                mode = mode.model_copy(update={"duration_min": guess})
            modes.append(mode)
        activities.append(act.model_copy(update={"modes": modes}))
    inst = Instance(source=Source(dataset="backend", instance=spec.request_id or "request"),
                    domain_profile=spec.domain_profile, objective_weights=spec.objective_weights,
                    resources=spec.resources, jobs=spec.jobs, activities=activities,
                    precedences=spec.precedences, setup_times=spec.setup_times)
    return inst, adjustments


def check_spec(spec: ProblemSpec, inst: Instance) -> list[dict[str, str]]:
    """Regole della tabella B.1 non coperte da ``validate_instance``: versione e pesi."""
    errors: list[dict[str, str]] = []
    if spec.spec_version.split(".")[0] != SPEC_VERSION.split(".")[0]:
        errors.append({"code": "UNSUPPORTED_SPEC_VERSION", "path": "spec_version",
                       "message": f"Versione {spec.spec_version} non supportata (attesa {SPEC_VERSION})"})
    weights = spec.objective_weights
    if weights is not None and (any(v < 0 for v in weights.values()) or not any(weights.values())):
        errors.append({"code": "INVALID_WEIGHTS", "path": "objective_weights",
                       "message": "Pesi negativi o tutti nulli"})
    errors += [{"code": i.code, "path": i.path, "message": i.message} for i in validate_instance(inst)]
    return errors


# ---------------------------------------------------------------- risoluzione

def solve(spec: ProblemSpec) -> PlanResult:
    t0 = perf_counter()
    inst, adjustments = to_instance(spec)
    errors = check_spec(spec, inst)
    if errors:
        n = len(errors)
        raise ServiceError(422, "Validation failed", f"La ProblemSpec contiene {n} error{'e' if n == 1 else 'i'}", errors)

    warnings: list[str] = []
    if spec.fixed_assignments:
        warnings.append("fixed_assignments non ancora supportate: ignorate")

    if spec.options.solver == "EDD":
        result = solve_edd(inst)
    elif spec.options.solver == "ATC":
        result = run(inst, make_atc(2.0), "ATC")
    elif _policy is None:
        # Policy M2 non caricata: si usa il metodo di riserva, se ammesso
        if not spec.options.allow_fallback:
            raise ServiceError(503, "Service unavailable",
                               "La policy M2 non è disponibile e la richiesta non ammette il fallback")
        result = portfolio.choose(inst).result
        if result.status != "INFEASIBLE":
            result = result.model_copy(update={"status": "FALLBACK", "fallback_reason": "ERROR"})
            warnings.append(f"Policy M2 non disponibile: piano della regola {result.solver} "
                            "con il costo composto più basso")
    else:
        result = _with_policy(spec, inst, _policy, t0, warnings)

    if adjustments:
        warnings.append(f"{len(adjustments)} durate mancanti stimate con un valore di default (M1 non disponibile)")
    total = round((perf_counter() - t0) * 1000)
    return result.model_copy(update={
        "request_id": spec.request_id,
        "context_adjustments": adjustments,
        "warnings": warnings + result.warnings,
        "timing_ms": {**result.timing_ms, "total": total},
    })


def _with_policy(spec: ProblemSpec, inst: Instance, policy: Any, t0: float,
                 warnings: list[str]) -> PlanResult:
    """Portafoglio con la policy caricata: il piano più economico tra policy e regole."""
    deadline = t0 + spec.options.time_limit_ms / 1000 * POLICY_TIME_SHARE
    choice = portfolio.choose(inst, policy.make_rule, deadline)
    result = choice.result
    timing = {"policy": round(choice.policy_ms)}
    if choice.policy_error:
        log.error("Policy %s in errore: %s", policy.version, choice.policy_error)
    if result.status == "INFEASIBLE":
        return result.model_copy(update={"timing_ms": timing})
    if choice.from_policy:
        if choice.source != "POLICY":
            variant = choice.source.split("@", 1)[1]
            warnings.append(f"Piano della policy costruito con i pesi della variante {variant}: "
                            "costa meno, secondo i pesi della richiesta, di quello costruito con i "
                            "pesi della richiesta")
        return result.model_copy(update={"status": "OK", "solver": "POLICY", "confidence": None,
                                         "model_versions": {"policy": policy.version},
                                         "timing_ms": timing})
    if choice.policy_error:
        if not spec.options.allow_fallback:
            raise ServiceError(503, "Service unavailable",
                               "La policy M2 è in errore e la richiesta non ammette il fallback")
        warnings.append(f"Policy M2 in errore: piano della regola {choice.source} "
                        "con il costo composto più basso")
        return result.model_copy(update={"status": "FALLBACK", "fallback_reason": "ERROR",
                                         "timing_ms": timing})
    policy_cost = min((c for n, c in choice.costs.items() if n.startswith("POLICY") and c is not None),
                      default=None)
    detail = (f" ({choice.cost:.4f} contro {policy_cost:.4f})" if policy_cost is not None
              else " (la policy non ha trovato un piano ammissibile)")
    warnings.append(f"La regola {choice.source} costa meno della policy {policy.version}{detail}: "
                    "si restituisce il suo piano")
    return result.model_copy(update={"status": "OK", "timing_ms": timing})


# ---------------------------------------------------------------- policy M2

_policy: Any | None = None        # oggetto con .version (str) e .make_rule() -> Rule


def load_policy(model_dir: str | Path) -> Any:
    """Carica un modello pubblicato con la funzione indicata in ``meta.json["loader"]``."""
    model_dir = Path(model_dir)
    meta = json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))
    loader = meta.get("loader")
    if not loader or ":" not in loader:
        raise ValueError(f"{model_dir}: meta.json senza 'loader' (modulo:funzione); "
                         "pubblica il modello con 'm2.ranker publish'")
    module, func = loader.split(":", 1)
    policy = getattr(importlib.import_module(module), func)(model_dir)
    if not getattr(policy, "version", None) or not callable(getattr(policy, "make_rule", None)):
        raise TypeError(f"{loader} non ha restituito un oggetto con version e make_rule")
    return policy


def set_policy(policy: Any | None) -> None:
    """Imposta (o toglie, con None) la policy in uso; svuota la cache delle risposte."""
    global _policy
    _policy = policy
    _cache.clear()


def _load_policy_from_env() -> None:
    path = os.environ.get(POLICY_ENV)
    if not path:
        log.info("%s non impostata: /optimize usa il metodo di riserva (regole)", POLICY_ENV)
        return
    try:
        set_policy(load_policy(path))
        log.info("Policy M2 %s caricata da %s", _policy.version, path)
    except Exception:  # il servizio parte comunque, col metodo di riserva; /health lo mostra
        log.exception("Impossibile caricare la policy M2 da %s", path)


# ---------------------------------------------------------------- applicazione FastAPI

app = FastAPI(title="FlowSync AI Inference Service", version="0.2.0",
              description="Contratto B: ProblemSpec -> PlanResult")

_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
_load_policy_from_env()


def require_service_key(x_service_key: str | None = Header(default=None)) -> None:
    expected = os.environ.get("FLOWSYNC_AI_SERVICE_KEY")
    if expected and x_service_key != expected:
        raise ServiceError(401, "Unauthorized", "Header X-Service-Key mancante o errato")


@app.exception_handler(ServiceError)
async def _service_error(request: Request, exc: ServiceError) -> JSONResponse:
    return _problem(exc.status, exc.title, exc.detail, request.url.path, exc.errors)


@app.exception_handler(RequestValidationError)
async def _shape_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # JSON illeggibile = 400; JSON leggibile ma con la forma sbagliata = 422 (contratto, §0)
    if any(e.get("type") == "json_invalid" for e in exc.errors()):
        return _problem(400, "Bad request", "JSON malformato", request.url.path)
    errors = [{"code": "SCHEMA_VIOLATION",
               "path": ".".join(str(p) for p in e.get("loc", [])[1:]),
               "message": e.get("msg", "")} for e in exc.errors()]
    return _problem(422, "Validation failed", f"La ProblemSpec non rispetta lo schema ({len(errors)} errori)",
                    request.url.path, errors)


@app.get("/health")
def health() -> dict[str, Any]:
    loaded = {"policy": _policy.version} if _policy is not None else {}
    return {"status": "UP", "models_loaded": loaded,
            "cp_sat_available": importlib.util.find_spec("ortools") is not None}


@app.post("/validate", dependencies=[Depends(require_service_key)])
def validate(spec: ProblemSpec) -> dict[str, Any]:
    inst, adjustments = to_instance(spec)
    errors = check_spec(spec, inst)
    if errors:
        raise ServiceError(422, "Validation failed", f"La ProblemSpec contiene {len(errors)} errori", errors)
    return {"valid": True, "estimated_durations": len(adjustments)}


@app.post("/optimize", dependencies=[Depends(require_service_key)])
def optimize(spec: ProblemSpec) -> dict[str, Any]:
    # request_id rende la chiamata idempotente: un retry riceve lo stesso risultato (contratto B.4).
    # Nella chiave c'è anche l'impronta del corpo: un id riusato con dati diversi non riceve un piano vecchio.
    key = (f"{spec.request_id}|{hashlib.sha256(spec.model_dump_json().encode()).hexdigest()}"
           if spec.request_id else None)
    if key and key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    body = solve(spec).model_dump(mode="json")
    if key:
        _cache[key] = body
        if len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return body


__all__ = ["app", "ProblemSpec", "solve", "to_instance", "load_policy", "set_policy"]
