-- FlowSync · seed dev V106 · Scenario della demo del 18 dicembre 2026 e versione attiva della policy M2
-- Con le sole C-101…C-104 i tre piani e le due regole davano lo stesso Gantt: qui sei commesse in più (C-105…C-110),
-- acciaio e inox su laser e frese (cambio di materiale: 20 minuti), due colori in verniciatura (30 minuti), scadenze
-- strette all'inizio della settimana. Pianificando C-101…C-103 e C-105…C-110 la settimana prossima, con i cursori di
-- default, il servizio AI con la policy m2-lgbm-1.0.0 dà (misurato l'8/12/2026 con la stessa ProblemSpec):
--   ECONOMIC  ritardo pesato 1115, 2 commesse in ritardo, setup 150 min
--   BALANCED  ritardo pesato  875, 2 in ritardo, setup 210 min   (FAST uguale a BALANCED)
--   ATC       ritardo pesato  960, 3 in ritardo, setup 250 min
--   EDD       ritardo pesato 1875, 5 in ritardo, setup 230 min
-- tutti con fine dei lavori al minuto 1440 (mercoledì sera). Le date partono dal lunedì successivo al giorno in cui
-- il seed si applica (come V104): per la demo ricreare il DB di sviluppo nella settimana della demo.

-- lunedì prossimo (DAYOFWEEK: 1 = domenica, 2 = lunedì); se oggi è lunedì, quello della settimana dopo
SET @mon = CURDATE() + INTERVAL IF((9 - DAYOFWEEK(CURDATE())) % 7 = 0, 7, (9 - DAYOFWEEK(CURDATE())) % 7) DAY;

-- il fermo di CNC2 del seed V104 torna sul martedì della stessa settimana (8–17 a Roma = 7–16 UTC)
UPDATE unavailability u JOIN resource r ON r.id = u.resource_id
SET u.starts_at = TIMESTAMP(@mon + INTERVAL 1 DAY, '07:00:00'),
    u.ends_at   = TIMESTAMP(@mon + INTERVAL 1 DAY, '16:00:00')
WHERE r.code = 'CNC2' AND u.note = 'Manutenzione programmata' AND u.planning_request_id IS NULL
  AND u.starts_at > '2026-11-30';

-- scadenze delle commesse esistenti, nella stessa settimana (orari UTC: 11:00 = 12:00 a Roma, 15:00 = 16:00)
UPDATE work_order SET due_at = TIMESTAMP(@mon + INTERVAL 3 DAY, '11:00:00') WHERE code = 'C-101';
UPDATE work_order SET due_at = TIMESTAMP(@mon + INTERVAL 3 DAY, '15:00:00') WHERE code = 'C-102';
UPDATE work_order SET due_at = TIMESTAMP(@mon + INTERVAL 2 DAY, '15:00:00') WHERE code = 'C-103';

INSERT INTO work_order (code, title, client_name, profile_id, due_at, priority, weight, status, created_by)
SELECT v.code, v.title, v.client, p.id, TIMESTAMP(@mon + INTERVAL v.d DAY, v.h), v.prio, v.w, 'READY', u.id
FROM (SELECT 'C-105' code, 'Ringhiera inox' title, 'Ferri Costruzioni' client, 0 d, '15:00:00' h, 'HIGH' prio, 3.00 w
      UNION ALL SELECT 'C-106', 'Struttura soppalco', 'Logistica Adriatica', 1, '15:00:00', 'HIGH',   3.00
      UNION ALL SELECT 'C-107', 'Carter inox',        'Meccanica Tronto',    1, '15:00:00', 'MEDIUM', 2.00
      UNION ALL SELECT 'C-108', 'Piastre di base',    'Edil Marche',         0, '11:00:00', 'LOW',    1.00
      UNION ALL SELECT 'C-109', 'Supporti inox',      'Inox Service',        1, '15:00:00', 'MEDIUM', 2.00
      UNION ALL SELECT 'C-110', 'Telaio macchina',    'Rinaldi Carrelli',    1, '11:00:00', 'LOW',    1.00) v
     JOIN domain_profile p ON p.code = 'FACTORY'
     JOIN app_user u ON u.username = 'pianificatore';

INSERT INTO activity (work_order_id, code, name, declared_duration_min, setup_family)
SELECT o.id, v.code, v.name, v.dur, v.fam
FROM work_order o
         JOIN (SELECT 'C-105' ord, 'T' code, 'Taglio' name, 70 dur, 'INOX' fam
               UNION ALL SELECT 'C-105', 'F', 'Fresatura',    180, 'INOX'
               UNION ALL SELECT 'C-105', 'S', 'Saldatura',    130, 'INOX'
               UNION ALL SELECT 'C-105', 'C', 'Collaudo',     35,  NULL
               UNION ALL SELECT 'C-106', 'T', 'Taglio',       145, 'ACCIAIO'
               UNION ALL SELECT 'C-106', 'P', 'Piegatura',    85,  'ACCIAIO'
               UNION ALL SELECT 'C-106', 'S', 'Saldatura',    215, 'ACCIAIO'
               UNION ALL SELECT 'C-106', 'V', 'Verniciatura', 70,  'RAL9005'
               UNION ALL SELECT 'C-106', 'C', 'Collaudo',     55,  NULL
               UNION ALL SELECT 'C-107', 'T', 'Taglio',       55,  'INOX'
               UNION ALL SELECT 'C-107', 'F', 'Fresatura',    240, 'INOX'
               UNION ALL SELECT 'C-107', 'V', 'Verniciatura', 115, 'RAL7035'
               UNION ALL SELECT 'C-107', 'C', 'Collaudo',     45,  NULL
               UNION ALL SELECT 'C-108', 'T', 'Taglio',       130, 'ACCIAIO'
               UNION ALL SELECT 'C-108', 'F', 'Fresatura',    145, 'ACCIAIO'
               UNION ALL SELECT 'C-108', 'P', 'Piegatura',    60,  'ACCIAIO'
               UNION ALL SELECT 'C-108', 'C', 'Collaudo',     35,  NULL
               UNION ALL SELECT 'C-109', 'T', 'Taglio',       35,  'INOX'
               UNION ALL SELECT 'C-109', 'S', 'Saldatura',    110, 'INOX'
               UNION ALL SELECT 'C-109', 'V', 'Verniciatura', 55,  'RAL9005'
               UNION ALL SELECT 'C-109', 'C', 'Collaudo',     20,  NULL
               UNION ALL SELECT 'C-110', 'T', 'Taglio',       180, 'ACCIAIO'
               UNION ALL SELECT 'C-110', 'F', 'Fresatura',    195, 'ACCIAIO'
               UNION ALL SELECT 'C-110', 'S', 'Saldatura',    145, 'ACCIAIO'
               UNION ALL SELECT 'C-110', 'V', 'Verniciatura', 95,  'RAL7035'
               UNION ALL SELECT 'C-110', 'C', 'Collaudo',     70,  NULL) v ON v.ord = o.code;

-- risorse ammesse; dur = durata su quella risorsa se diversa da quella dichiarata
INSERT INTO activity_resource (activity_id, resource_id, duration_min)
SELECT a.id, r.id, m.dur
FROM activity a
         JOIN work_order o ON o.id = a.work_order_id
         JOIN (SELECT 'C-105' ord, 'T' act, 'LASER' res, NULL dur
               UNION ALL SELECT 'C-105', 'F', 'CNC1',  NULL
               UNION ALL SELECT 'C-105', 'F', 'CNC2',  155
               UNION ALL SELECT 'C-105', 'S', 'WELD1', NULL
               UNION ALL SELECT 'C-105', 'S', 'WELD2', NULL
               UNION ALL SELECT 'C-105', 'C', 'QC',    NULL
               UNION ALL SELECT 'C-106', 'T', 'LASER', NULL
               UNION ALL SELECT 'C-106', 'P', 'PRESS', NULL
               UNION ALL SELECT 'C-106', 'S', 'WELD2', NULL
               UNION ALL SELECT 'C-106', 'S', 'WELD1', 240
               UNION ALL SELECT 'C-106', 'V', 'PAINT', NULL
               UNION ALL SELECT 'C-106', 'C', 'QC',    NULL
               UNION ALL SELECT 'C-107', 'T', 'LASER', NULL
               UNION ALL SELECT 'C-107', 'F', 'CNC2',  NULL
               UNION ALL SELECT 'C-107', 'F', 'CNC1',  275
               UNION ALL SELECT 'C-107', 'V', 'PAINT', NULL
               UNION ALL SELECT 'C-107', 'C', 'QC',    NULL
               UNION ALL SELECT 'C-108', 'T', 'LASER', NULL
               UNION ALL SELECT 'C-108', 'F', 'CNC1',  NULL
               UNION ALL SELECT 'C-108', 'F', 'CNC2',  NULL
               UNION ALL SELECT 'C-108', 'P', 'PRESS', NULL
               UNION ALL SELECT 'C-108', 'C', 'QC',    NULL
               UNION ALL SELECT 'C-109', 'T', 'LASER', NULL
               UNION ALL SELECT 'C-109', 'S', 'WELD1', NULL
               UNION ALL SELECT 'C-109', 'S', 'WELD2', NULL
               UNION ALL SELECT 'C-109', 'V', 'PAINT', NULL
               UNION ALL SELECT 'C-109', 'C', 'QC',    NULL
               UNION ALL SELECT 'C-110', 'T', 'LASER', NULL
               UNION ALL SELECT 'C-110', 'F', 'CNC1',  NULL
               UNION ALL SELECT 'C-110', 'F', 'CNC2',  175
               UNION ALL SELECT 'C-110', 'S', 'WELD1', NULL
               UNION ALL SELECT 'C-110', 'S', 'WELD2', NULL
               UNION ALL SELECT 'C-110', 'V', 'PAINT', NULL
               UNION ALL SELECT 'C-110', 'C', 'QC',    NULL) m ON m.ord = o.code AND m.act = a.code
         JOIN resource r ON r.code = m.res;

-- catene lineari: Taglio -> ... -> Collaudo
INSERT INTO precedence (predecessor_id, successor_id)
SELECT p.id, s.id
FROM (SELECT 'C-105' ord, 'T' pre, 'F' suc UNION ALL SELECT 'C-105', 'F', 'S' UNION ALL SELECT 'C-105', 'S', 'C'
      UNION ALL SELECT 'C-106', 'T', 'P' UNION ALL SELECT 'C-106', 'P', 'S' UNION ALL SELECT 'C-106', 'S', 'V'
      UNION ALL SELECT 'C-106', 'V', 'C'
      UNION ALL SELECT 'C-107', 'T', 'F' UNION ALL SELECT 'C-107', 'F', 'V' UNION ALL SELECT 'C-107', 'V', 'C'
      UNION ALL SELECT 'C-108', 'T', 'F' UNION ALL SELECT 'C-108', 'F', 'P' UNION ALL SELECT 'C-108', 'P', 'C'
      UNION ALL SELECT 'C-109', 'T', 'S' UNION ALL SELECT 'C-109', 'S', 'V' UNION ALL SELECT 'C-109', 'V', 'C'
      UNION ALL SELECT 'C-110', 'T', 'F' UNION ALL SELECT 'C-110', 'F', 'S' UNION ALL SELECT 'C-110', 'S', 'V'
      UNION ALL SELECT 'C-110', 'V', 'C') e
         JOIN work_order o ON o.code = e.ord
         JOIN activity p ON p.work_order_id = o.id AND p.code = e.pre
         JOIN activity s ON s.work_order_id = o.id AND s.code = e.suc;

-- Versione attiva della policy M2 (contratto C), come la registra dati/modelli/pubblicati/m2-lgbm-1.0.0/model_version.sql
-- ma già ACTIVE: le metriche su test soddisfano la regola di attivazione (gap_vs_atc <= 0 e gap_vs_edd <= 0).
-- Fuori dallo sviluppo la riga la scrive chi pubblica il modello, non un seed.
UPDATE model_version SET status = 'RETIRED'
WHERE model_name = 'M2_POLICY' AND status = 'ACTIVE' AND version <> 'm2-lgbm-1.0.0';
INSERT INTO model_version (model_name, version, artifact_uri, dataset_version, spec_version, metrics, status, activated_at)
VALUES ('M2_POLICY', 'm2-lgbm-1.0.0', 'modelli/pubblicati/m2-lgbm-1.0.0', 'v1', '1.0',
        JSON_OBJECT('gap_vs_cp_sat', 0.436696, 'win_rate_vs_atc', 0.8776, 'win_rate_vs_edd', 0.9388,
                    'avg_inference_ms', 14.05102, 'gap_vs_best_rule', -0.114341, 'win_rate_vs_best_rule', 0.7551,
                    'gap_vs_atc', -0.27324, 'gap_vs_edd', -0.389124, 'evaluation_split', 'test',
                    'evaluation_instances', 49),
        'ACTIVE', NOW(6))
ON DUPLICATE KEY UPDATE status = 'ACTIVE', activated_at = NOW(6);
