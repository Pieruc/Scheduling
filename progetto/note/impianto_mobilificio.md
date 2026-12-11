# Mobilificio Valle Verde: descrizione dell'impianto (ipotetico)

Impianto inventato per provare il caricamento con l'LLM (`./scripts/impianto_llm.py`). È scritto come lo racconterebbe un
responsabile di produzione, senza formato fisso: è l'LLM che deve ricavarne competenze, calendari, risorse e commesse.

---

Siamo un mobilificio artigianale. Lavoriamo dal lunedì al venerdì con un turno unico, dalle 8 alle 12 e dalle 13
alle 17. Solo la cabina di verniciatura fa due turni, dalle 6 alle 14 e dalle 14 alle 22, sempre dal lunedì al
venerdì. Chiudiamo il 24, il 25 e il 26 dicembre 2026 e il 1° gennaio 2027.

Le macchine e le persone del reparto:
- la sezionatrice (codice SEZ1), che taglia i pannelli e il massello: costa 40 euro l'ora;
- due centri di lavoro a controllo numerico per fresature e forature: il CNC-A (60 euro l'ora) e il CNC-B, più
  vecchio e un po' più lento (55 euro l'ora). Servono operatori con la competenza "CNC";
- la bordatrice (BORD), 35 euro l'ora, per applicare i bordi ai pannelli;
- la levigatrice (LEV), 30 euro l'ora, per cui serve la competenza "levigatura";
- la cabina di verniciatura (VERN), 45 euro l'ora, competenza "verniciatura", quella con due turni;
- per il montaggio c'è la squadra di montatori (SQUADRA-M, una squadra di tre persone, 50 euro l'ora) oppure il
  falegname Luca Bianchi (BIANCHI, 28 euro l'ora), che è più lento ma costa meno. Tutti e due hanno la competenza
  "montaggio";
- l'imballaggio (IMB), 25 euro l'ora.

Le commesse da fare, ognuna con le fasi nell'ordine in cui vanno fatte:

1. **M-301**, tavolo da pranzo in rovere per Casa Arredi, da consegnare entro mercoledì 16 dicembre 2026 alle 17,
   priorità alta. Taglio sulla sezionatrice 60 minuti; fresatura 90 minuti sul CNC-A oppure 105 sul CNC-B;
   levigatura 45 minuti; verniciatura (la durata non la sappiamo ancora, è una finitura nuova); montaggio 60 minuti
   con la squadra oppure 90 con Bianchi; imballaggio 20 minuti.
2. **M-302**, sei sedie in faggio per la Trattoria Il Borgo, entro venerdì 18 dicembre 2026, priorità media. Taglio
   45 minuti; fresatura 120 minuti sul CNC-A o 140 sul CNC-B; levigatura 60 minuti; verniciatura 80 minuti; montaggio
   con Bianchi 120 minuti; imballaggio 30 minuti.
3. **M-303**, armadio a tre ante per Casa Arredi, entro giovedì 17 dicembre 2026, priorità media. Taglio 90 minuti;
   bordatura 60 minuti; foratura per le cerniere solo sul CNC-A, 60 minuti; montaggio con la squadra 150 minuti;
   imballaggio 40 minuti.
4. **M-304**, libreria a giorno per lo Studio Ferri, entro lunedì 21 dicembre 2026, priorità bassa. Taglio 50
   minuti; bordatura 40 minuti; levigatura 30 minuti; verniciatura 70 minuti; montaggio con Bianchi 60 minuti;
   imballaggio 20 minuti.
5. **M-305**, bancone bar su misura per il Bar Centrale, entro venerdì 18 dicembre 2026, priorità alta. Il legno
   arriva martedì 15 dicembre 2026 alle 8, quindi non si può iniziare prima. Taglio 120 minuti; fresatura 180 minuti
   sul CNC-A o 200 sul CNC-B; levigatura 90 minuti; verniciatura (durata da stimare); montaggio con la squadra 240
   minuti; imballaggio 45 minuti.
