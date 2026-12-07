-- FlowSync · seed dev V105 · Competenze delle macchine e reparto dell'operatore
-- L'operatore vede le attività delle macchine che richiedono una sua competenza: senza competenze sulle macchine
-- la sua giornata restava vuota. Le righe già inserite a mano (per esempio dal frontend) non si duplicano.

INSERT INTO resource_skill (resource_id, skill_id, level)
SELECT r.id, s.id, 1
FROM resource r
JOIN skill s ON (r.code IN ('WELD1', 'WELD2') AND s.code = 'WELD')
             OR (r.code IN ('CNC1', 'CNC2') AND s.code = 'CNC')
             OR (r.code = 'PAINT' AND s.code = 'PAINT')
WHERE NOT EXISTS (SELECT 1 FROM resource_skill x WHERE x.resource_id = r.id AND x.skill_id = s.id);

UPDATE app_user SET department = 'Reparto saldatura' WHERE username = 'operatore';
