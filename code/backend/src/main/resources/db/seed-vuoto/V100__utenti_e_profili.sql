-- FlowSync · database VUOTO (profili Spring dev,vuoto): solo quello che serve per entrare e pianificare, nessun impianto.
-- Utenti di prova (password "demo", solo sviluppo), profili di dominio e versione attiva della policy M2.
-- Risorse, calendari, competenze e commesse si caricano dopo, via API (per esempio con impianto_llm.py).
-- Non va mescolato con il seed dell'officina (db/seed): per passare dall'uno all'altro si ricrea il database.

INSERT INTO app_user (username, email, password_hash, full_name, role) VALUES
 ('amministratore', 'amministratore@flowsync.local', '$2b$10$nHQxffl8a6IKVNXn45JDou0zjdXJKy2DpBd8c7l0ubm3sOoLUKEru', 'Amministratore', 'ADMIN'),
 ('pianificatore',  'pianificatore@flowsync.local',  '$2b$10$nHQxffl8a6IKVNXn45JDou0zjdXJKy2DpBd8c7l0ubm3sOoLUKEru', 'Giulia Neri',    'PLANNER'),
 ('operatore',      'operatore@flowsync.local',      '$2b$10$nHQxffl8a6IKVNXn45JDou0zjdXJKy2DpBd8c7l0ubm3sOoLUKEru', 'Marco Rossi',    'OPERATOR');

INSERT INTO domain_profile (code, name, description, domain, default_weights, features, in_use) VALUES
 ('FACTORY', 'Officina meccanica', 'Job shop flessibile con setup: commesse di produzione su macchine e reparti', 'FACTORY',
  JSON_OBJECT('makespan', 0.3, 'weightedTardiness', 0.5, 'setup', 0.2),
  JSON_ARRAY('SEQUENCE_DEPENDENT_SETUP', 'ALTERNATIVE_RESOURCES', 'OVERTIME'), 0),
 ('PA', 'Sportello comunale', 'Pratiche che passano tra uffici con scadenze di legge', 'PUBLIC_ADMIN',
  JSON_OBJECT('makespan', 0.2, 'weightedTardiness', 0.8, 'setup', 0.0),
  JSON_ARRAY('HARD_DEADLINES', 'ALTERNATIVE_RESOURCES'), 0),
 ('PROJECT', 'Progetti', 'Attività di progetto con precedenze e risorse condivise (RCPSP)', 'PROJECT',
  JSON_OBJECT('makespan', 0.6, 'weightedTardiness', 0.4, 'setup', 0.0),
  JSON_ARRAY('GENERAL_PRECEDENCES', 'SHARED_RESOURCES'), 0);

-- come in V106: la policy M2 attiva (contratto C)
INSERT INTO model_version (model_name, version, artifact_uri, dataset_version, spec_version, metrics, status, activated_at)
VALUES ('M2_POLICY', 'm2-lgbm-1.0.0', 'modelli/pubblicati/m2-lgbm-1.0.0', 'v1', '1.0',
        JSON_OBJECT('gap_vs_cp_sat', 0.436696, 'win_rate_vs_atc', 0.8776, 'win_rate_vs_edd', 0.9388,
                    'avg_inference_ms', 14.05102, 'gap_vs_best_rule', -0.114341, 'win_rate_vs_best_rule', 0.7551,
                    'gap_vs_atc', -0.27324, 'gap_vs_edd', -0.389124, 'evaluation_split', 'test',
                    'evaluation_instances', 49),
        'ACTIVE', NOW(6));
