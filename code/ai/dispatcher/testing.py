"""Funzioni per costruire piccole istanze nei test (dispatcher, m1, m2).

``make`` costruisce un'istanza da liste compatte; ``plan_of`` riduce un PlanResult a
{attività: (inizio, fine, risorse)} per confrontarlo facilmente.
"""

from __future__ import annotations

from .schema import Instance


def make(resources, jobs, activities, precedences=(), setup_times=()) -> Instance:
    return Instance.model_validate({
        "source": {"dataset": "test", "instance": "t"},
        "resources": [r if isinstance(r, dict) else {"id": r} for r in resources],
        "jobs": [j if isinstance(j, dict) else {"id": j} for j in jobs],
        "activities": [
            {"id": aid, "job_id": job,
             "modes": [{"resource_ids": rids, "duration_min": d} for rids, d in modes],
             **extra}
            for aid, job, modes, *rest in activities for extra in [rest[0] if rest else {}]
        ],
        "precedences": [{"from": a, "to": b, **(x[0] if x else {})}
                        for a, b, *x in precedences],
        "setup_times": [{"resource_id": r, "from_activity": a, "to_activity": b,
                         "duration_min": d} for r, a, b, d in setup_times],
    })


def plan_of(result):
    return {a.activity_id: (a.start_min, a.end_min, a.resource_ids) for a in result.assignments}
