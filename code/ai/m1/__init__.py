"""M1, modello di contesto: stima le durate delle attività prima di pianificare, con incertezza.

Regressione quantile con LightGBM (10°, 50° e 90° percentile) sul logaritmo della durata e
calibrazione conformale dell'intervallo. Moduli:

- ``m1.logs``: converte i log di eventi in osservazioni (durata, feature, split);
- ``m1.model``: feature, codifica e ``ContextModel`` (stima, salvataggio, caricamento);
- ``m1.train``: training, calibrazione e valutazione contro le baseline storiche.

Scelte e risultati: ``docs/decisioni.md`` §9 ed esperimenti E11 ed E12 in ``docs/esperimenti.md``.
"""
