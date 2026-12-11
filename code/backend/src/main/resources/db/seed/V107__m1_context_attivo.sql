-- Versione attiva del modello di contesto M1 (contratto C), che il servizio AI carica da dati/modelli/m1-context.
-- Le metriche vengono da dati/modelli/m1-context/meta.json (validazione, famiglia FACTORY, modello M1): copertura
-- dell'intervallo 10°–90° percentile 0,8578, errore assoluto mediano relativo 0,4416, errore assoluto medio 93,36 min,
-- 816 stime. Il MAPE e il tempo di inferenza non sono in meta.json: mancano, non si stimano.
-- Fuori dallo sviluppo la riga la scrive chi pubblica il modello, non un seed.
INSERT INTO model_version (model_name, version, artifact_uri, dataset_version, spec_version, metrics, status, activated_at)
VALUES ('M1_CONTEXT', 'm1-context-2.0.0', 'modelli/m1-context', 'v2', '1.0',
        JSON_OBJECT('interval_coverage', 0.8578, 'duration_mdape', 0.4416, 'duration_mae_min', 93.36,
                    'evaluation_split', 'val', 'evaluation_family', 'FACTORY', 'evaluation_instances', 816),
        'ACTIVE', NOW(6))
ON DUPLICATE KEY UPDATE status = 'ACTIVE', activated_at = NOW(6);
