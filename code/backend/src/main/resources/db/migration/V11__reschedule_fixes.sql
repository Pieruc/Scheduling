-- FlowSync · V11 · Correzioni dopo le prove del frontend sul backend vero (27/11/2026)

-- Un fermo registrato da una ripianificazione ricorda la richiesta che l'ha creato: se la richiesta fallisce il fermo
-- si cancella, e una ripianificazione corretta dello stesso piano sostituisce il fermo della prova precedente
ALTER TABLE unavailability
    ADD COLUMN planning_request_id BIGINT NULL AFTER note,
    ADD CONSTRAINT fk_unav_request FOREIGN KEY (planning_request_id) REFERENCES planning_request (id) ON DELETE SET NULL;

-- Reparto dell'utente (contratto A.1: department, es. "Reparto saldatura"); prima si usava il nome della risorsa
ALTER TABLE app_user
    ADD COLUMN department VARCHAR(100) NULL AFTER full_name;
