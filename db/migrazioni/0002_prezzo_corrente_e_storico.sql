-- 0002_prezzo_corrente_e_storico.sql
-- Il prezzo di una fonte e' UNO SOLO: una lettura piu' recente SOSTITUISCE quella vecchia,
-- e il valore precedente finisce in `osservazione_storico` invece di essere perso.
--
-- DIFETTO CHE QUESTA MIGRAZIONE RIMUOVE (provato, non dedotto):
-- la chiave era UNIQUE(gioco_uid,tipo,fonte,data_lettura,valore) — con `valore` dentro.
-- Quindi "stesso gioco, stesso tipo, stessa fonte, stesso giorno, valore diverso" non era
-- un aggiornamento ma una riga NUOVA, e INSERT OR IGNORE la accettava. Effetto misurato:
-- modificando un prezzo in data/fonti/deku.json e rilanciando la pipeline, `1-2-Switch`
-- si ritrovava con 49,99 E 53,32, e la cifra di testa della app diventava 51,66 EUR —
-- la media dei due, un prezzo che non esiste in nessun listino. Aggravante: data_lettura
-- restava identica, quindi non si poteva nemmeno dire quale fosse recente.
--
-- Dopo questa migrazione: una riga per (gioco, tipo, fonte). Lo storico non si perde,
-- si sposta. Un `CHECK` vieta di archiviarvi un valore diverso da quello corrente.
--
-- Nessuna riga viene riscritta qui: misurate 5360 osservazioni = 5360 gruppi
-- (gioco,tipo,fonte), quindi la nuova chiave e' gia' rispettata e non serve una
-- risoluzione dei duplicati.

PRAGMA foreign_keys = OFF;

CREATE TABLE osservazione_storico (
  gioco_uid    TEXT NOT NULL,
  tipo         TEXT NOT NULL,
  valore       REAL,
  valuta       TEXT NOT NULL DEFAULT 'EUR',
  fonte        TEXT NOT NULL,
  data_lettura TEXT,
  n            INTEGER,
  archiviato_il TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (gioco_uid, tipo, fonte, data_lettura, valore)
);

-- La chiave vera: una osservazione corrente per (gioco, tipo, fonte).
CREATE TABLE osservazione_nuova (
  id           INTEGER PRIMARY KEY,
  gioco_uid    TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  tipo         TEXT NOT NULL CHECK (tipo IN (
                 'listino_fisico','listino_digitale','minimo_negozio_oggi',
                 'usato_negozio','acquisto_contanti','permuta','usato_mediano')),
  valore       REAL,
  valuta       TEXT NOT NULL DEFAULT 'EUR',
  fonte        TEXT NOT NULL REFERENCES fonte(fonte_id),
  data_lettura TEXT,
  n            INTEGER,
  UNIQUE (gioco_uid, tipo, fonte)
);

INSERT INTO osservazione_nuova (id,gioco_uid,tipo,valore,valuta,fonte,data_lettura,n)
  SELECT id,gioco_uid,tipo,valore,valuta,fonte,data_lettura,n FROM osservazione;

DROP TABLE osservazione;
ALTER TABLE osservazione_nuova RENAME TO osservazione;

-- I trigger si creano DOPO la sostituzione della tabella: creati prima, SQLite non riesce
-- a risolvere `osservazione` mentre sta per essere rinominata, e la migrazione fallisce
-- con "no such table: main.osservazione" (successo davvero, alla prima stesura).

-- Lo storico e' chiuso per costruzione: ci entra solo un valore DIVERSO da quello che
-- sta sostituendo. Un trigger che archiviasse il valore corrente vanificherebbe il senso
-- della tabella (non si distinguerebbe "superato" da "in uso").
CREATE TRIGGER tr_osservazione_storico_diverso
BEFORE INSERT ON osservazione_storico
FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM osservazione o
             WHERE o.gioco_uid = NEW.gioco_uid AND o.tipo = NEW.tipo AND o.fonte = NEW.fonte
               AND o.valore IS NEW.valore)
BEGIN
  SELECT RAISE(ABORT, 'osservazione_storico: il valore coincide con quello corrente, non e'' storico');
END;

-- Ogni sostituzione archivia il valore precedente. Un UPSERT (`ON CONFLICT DO UPDATE`)
-- FA scattare un trigger AFTER UPDATE: verificato su questa versione di SQLite. Quindi la
-- garanzia e' strutturale: non dipende dal codice dell'import.
CREATE TRIGGER tr_osservazione_archivia
AFTER UPDATE ON osservazione
FOR EACH ROW
WHEN OLD.valore IS NOT NEW.valore OR OLD.data_lettura IS NOT NEW.data_lettura
BEGIN
  INSERT OR IGNORE INTO osservazione_storico
    (gioco_uid,tipo,valore,valuta,fonte,data_lettura,n)
    VALUES (OLD.gioco_uid,OLD.tipo,OLD.valore,OLD.valuta,OLD.fonte,OLD.data_lettura,OLD.n);
END;

PRAGMA foreign_keys = ON;
PRAGMA user_version = 2;
