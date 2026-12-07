"""M2, policy del Dispatcher: dà un punteggio ai candidati a ogni passo.

- ``features``: le feature dei candidati, uguali in training e inferenza;
- ``teacher``: il teacher CP-SAT (solo offline) che produce le etichette;
- ``dataset``: rigioca il teacher nel Dispatcher e costruisce il dataset per imitazione.

Usa il pacchetto ``dispatcher`` (simulatore, regole, schema).
"""
