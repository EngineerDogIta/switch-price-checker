-- 0003_valute_e_cambio.sql
-- I prezzi possono arrivare da fonti in valuta diversa dall'euro (CeX UK vende in GBP),
-- e l'app deve poter mostrare l'equivalente in euro SENZA mentire sul numero:
-- un importo convertito a un cambio vecchio non e' lo stesso numero di un importo in euro.
--
-- La colonna `osservazione.valuta` esiste dalla baseline (default 'EUR') ma non era mai
-- usata: tutte le fonti erano italiane. Qui diventa operativa, e si aggiunge il cambio
-- come DATO, con la sua data e la sua fonte.
--
-- PERCHE' IL CAMBIO STA NEL DB E NON SI SCARICA A RUNTIME. L'app e' offline-first per
-- progetto (funziona in aereo, e in negozio il segnale non c'e'): un tasso ottenuto in
-- tempo reale sarebbe un requisito di rete. Quindi si scarica al momento della
-- rigenerazione dei dati, si salva qui con la data, e l'app converte in locale.
-- Il numero mostrato e' verificabile: accanto c'e' il cambio usato e il giorno.
--
-- Nessuna riga riscritta: la tabella e' nuova.

CREATE TABLE cambio (
  valuta       TEXT NOT NULL,              -- 'GBP', 'USD', ...
  base         TEXT NOT NULL DEFAULT 'EUR',-- la valuta in cui si converte
  tasso        REAL NOT NULL,              -- quanti EUR vale 1 unita' di `valuta`
  fonte        TEXT NOT NULL,              -- da dove viene il tasso
  data_lettura TEXT NOT NULL,              -- il giorno del tasso (ISO)
  PRIMARY KEY (valuta, base)
);

-- Una riga per valuta (l'ultimo tasso letto). La storia non serve all'app: serve al
-- verificatore, che deve poter dire «questo prezzo e' stato convertito con QUEL tasso».
CREATE TABLE cambio_storico (
  valuta       TEXT NOT NULL,
  base         TEXT NOT NULL,
  tasso        REAL NOT NULL,
  fonte        TEXT NOT NULL,
  data_lettura TEXT NOT NULL,
  archiviato_il TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (valuta, base, tasso, data_lettura)
);

-- Il trigger si crea DOPO la tabella che nomina: creato prima, SQLite non riesce a
-- risolvere il bersaglio (e' lo stesso errore pagato nella migrazione 0002).
CREATE TRIGGER tr_cambio_aggiorna
AFTER UPDATE ON cambio
FOR EACH ROW
WHEN OLD.tasso IS NOT NEW.tasso OR OLD.data_lettura IS NOT NEW.data_lettura
BEGIN
  INSERT OR IGNORE INTO cambio_storico(valuta, base, tasso, fonte, data_lettura)
    VALUES (OLD.valuta, OLD.base, OLD.tasso, OLD.fonte, OLD.data_lettura);
END;

PRAGMA user_version = 3;
