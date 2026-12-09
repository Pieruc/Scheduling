"""Il modello di contesto M1: feature, codifica e stima delle durate con intervallo.

M1 stima la durata di un'attività prima della pianificazione, con un intervallo di incertezza:

- tre regressori quantile LightGBM (10°, 50° e 90° percentile) sul logaritmo della durata,
  ``log(1 + minuti)``, che rende confrontabili attività di pochi minuti e di molti giorni;
- calibrazione conformale (*conformalized quantile regression*, Romano et al. 2019): sull'insieme
  ``calib``, mai visto dal fit, si misura di quanto l'intervallo [q10, q90] deve allargarsi (o
  stringersi) perché contenga la durata vera con la frequenza voluta, di default l'80%.

La stima restituita è la mediana (``value``) con l'intervallo calibrato (``low``, ``high``), in
minuti: è il campo ``estimate`` del contratto (``value``, ``low``, ``high``).

Le feature sono solo quelle note prima di pianificare (vedi ``m1.logs``). Nella ProblemSpec
arrivano da ``activities[].features`` (``activity_type``, ``category``, ``variant``,
``quantity``), dalla risorsa del modo, dall'ordine delle attività nel job e dal rilascio del job;
storia e carico (``HISTORY``, vedi ``m1.history``) dalle durate reali e dai lavori aperti.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np

CATEGORICAL = ["activity", "resource", "category", "variant"]
NUMERIC_BASE = ["quantity", "position", "repeat", "case_weekday", "case_hour"]
# storia recente e carico all'inizio del caso, calcolati solo dal passato (m1.history)
HISTORY = ["hist_act_med", "hist_act_n", "hist_res_act_med", "hist_all_med",
           "open_cases", "res_open"]
NUMERIC = NUMERIC_BASE + HISTORY
FEATURES = CATEGORICAL + NUMERIC
CALENDAR = ("case_weekday", "case_hour")
QUANTILES = (0.1, 0.5, 0.9)


def to_log(minutes):
    return np.log1p(np.maximum(np.asarray(minutes, dtype=float), 0.0))


def from_log(values):
    return np.expm1(np.asarray(values, dtype=float)).clip(min=0.0)


def _num(value: Any) -> float:
    if value is None or value == "":
        return math.nan
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def case_calendar(row: Mapping[str, Any]) -> tuple[float, float]:
    """Giorno della settimana e ora di inizio del caso, nel fuso orario del log."""
    if "case_weekday" in row or "case_hour" in row:
        return _num(row.get("case_weekday")), _num(row.get("case_hour"))
    value = row.get("case_start")
    if not value:
        return math.nan, math.nan
    t = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    return float(t.weekday()), t.hour + t.minute / 60.0


class Encoder:
    """Codici interi delle feature categoriali, ricavati dai dati di fit.

    Un valore mai visto diventa mancante (NaN): LightGBM lo tratta come tale, quindi una nuova
    risorsa o un nuovo tipo di attività non rompono la stima, la rendono solo meno precisa."""

    def __init__(self, categories: dict[str, list[str]], numeric: list[str] | None = None):
        self.categories = categories
        self.numeric = list(NUMERIC if numeric is None else numeric)
        self._index = {f: {v: i for i, v in enumerate(vals)} for f, vals in categories.items()}

    @property
    def features(self) -> list[str]:
        return CATEGORICAL + self.numeric

    @classmethod
    def fit(cls, rows: Iterable[Mapping[str, Any]], numeric: list[str] | None = None) -> "Encoder":
        values: dict[str, set[str]] = {f: set() for f in CATEGORICAL}
        for r in rows:
            for f in CATEGORICAL:
                v = r.get(f) or ""
                if v:
                    values[f].add(str(v))
        return cls({f: sorted(v) for f, v in values.items()}, numeric)

    def matrix(self, rows: Iterable[Mapping[str, Any]]) -> np.ndarray:
        out = []
        for r in rows:
            row = [float(self._index[f].get(str(r.get(f) or ""), math.nan)) if r.get(f) else math.nan
                   for f in CATEGORICAL]
            weekday, hour = case_calendar(r)
            for f in self.numeric:
                row.append(weekday if f == "case_weekday" else hour if f == "case_hour"
                           else _num(r.get(f)))
            out.append(row)
        return np.asarray(out, dtype=float).reshape(-1, len(self.features))


@dataclass(frozen=True)
class Estimate:
    value: float
    low: float
    high: float


def conformal_margin(lo: np.ndarray, hi: np.ndarray, y: np.ndarray, alpha: float) -> float:
    """Margine della CQR: quantile ``ceil((n+1)(1-alpha))/n`` dei punteggi
    ``max(lo - y, y - hi)``. Positivo allarga l'intervallo, negativo lo stringe."""
    scores = np.maximum(lo - y, y - hi)
    n = len(scores)
    if n == 0:
        return 0.0
    level = min(1.0, math.ceil((n + 1) * (1 - alpha)) / n)
    return float(np.quantile(scores, level, method="higher"))


class ContextModel:
    """M1 addestrato per una famiglia di log: tre modelli quantile e il margine conformale."""

    def __init__(self, boosters: dict[float, Any], encoder: Encoder, margin: float,
                 meta: dict[str, Any]):
        self.boosters = boosters
        self.encoder = encoder
        self.margin = margin
        self.meta = meta

    def predict_log(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Quantili grezzi in scala logaritmica, riordinati perché non si incrocino."""
        q = np.sort(np.column_stack([self.boosters[a].predict(X) for a in QUANTILES]), axis=1)
        return q[:, 0], q[:, 1], q[:, 2]

    def interval_log(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        lo, mid, hi = self.predict_log(X)
        lo, hi = lo - self.margin, hi + self.margin
        return np.minimum(lo, mid), mid, np.maximum(hi, mid)

    def recalibrate(self, rows: Iterable[Mapping[str, Any]], alpha: float | None = None) -> float:
        """Ricalcola il margine conformale su durate reali recenti (righe con ``duration_min``).

        Da chiamare periodicamente in produzione: se il processo cambia (durate più brevi,
        operatori nuovi) l'intervallo torna alla copertura voluta senza riaddestrare."""
        rows = list(rows)
        a = self.meta.get("alpha", 0.2) if alpha is None else alpha
        lo, _, hi = self.predict_log(self.encoder.matrix(rows))
        self.margin = conformal_margin(lo, hi, to_log([float(r["duration_min"]) for r in rows]), a)
        return self.margin

    def estimate(self, rows: Iterable[Mapping[str, Any]]) -> list[Estimate]:
        lo, mid, hi = (from_log(v) for v in self.interval_log(self.encoder.matrix(rows)))
        return [Estimate(round(float(m), 1), round(float(a), 1), round(float(b), 1))
                for a, m, b in zip(lo, mid, hi)]

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        for a, b in self.boosters.items():
            b.save_model(str(folder / f"q{round(a * 100):02d}.txt"))
        meta = dict(self.meta, features=self.encoder.features, categorical=CATEGORICAL,
                    quantiles=list(QUANTILES), conformal_margin=self.margin,
                    categories=self.encoder.categories)
        (folder / "model.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                           encoding="utf-8")

    @classmethod
    def load(cls, folder: Path) -> "ContextModel":
        import lightgbm as lgb

        meta = json.loads((folder / "model.json").read_text(encoding="utf-8"))
        features = meta.get("features") or []
        numeric = features[len(CATEGORICAL):]
        if features[:len(CATEGORICAL)] != CATEGORICAL or not set(numeric) <= set(NUMERIC):
            raise ValueError(f"feature del modello non note al codice: {features}")
        boosters = {a: lgb.Booster(model_file=str(folder / f"q{round(a * 100):02d}.txt"))
                    for a in QUANTILES}
        meta = dict(meta)
        categories = meta.pop("categories")
        margin = meta.pop("conformal_margin")
        return cls(boosters, Encoder(categories, numeric), margin, meta)
