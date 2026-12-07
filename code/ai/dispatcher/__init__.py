"""Nucleo della parte AI di FlowSync: tutto ciò che serve a costruire un piano.

- ``schema``, ``validation``: schema delle istanze (contratto D) e controlli di consistenza;
- ``simulator``: il Dispatcher, che costruisce il piano una decisione alla volta;
- ``rules``: regole EDD e ATC (baseline e metodo di riserva);
- ``checker``: verifica indipendente di ammissibilità;
- ``plan``, ``objective``: PlanResult (contratto B.2), KPI e costo composto;
- ``generator``, ``calibration``, ``converters``, ``baselines``: istanze sintetiche, benchmark e
  valutazione delle regole;
- ``service``: servizio HTTP del contratto B.

I modelli stanno nei pacchetti ``m1`` (contesto) e ``m2`` (policy), che dipendono da questo e non
viceversa.
"""
