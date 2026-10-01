-- db/schema.sql — DDL CORRENTE del catalogo Switch.
--
-- ATTENZIONE: questo file e' lo stato *risultante* di db/migrazioni/*.sql applicate in
-- ordine. La catena delle migrazioni e' la fonte di verita' per un DB esistente; questo
-- file serve a costruirne uno da zero (test, ambienti nuovi) e deve restare allineato.
-- Non modificare `schema.sql` per cambiare lo schema: si aggiunge una migrazione 000N.
--
-- 0001_baseline.sql  schema iniziale
-- 0002_prezzo_corrente_e_storico.sql  prezzi correnti + storico
-- 0003_valute_e_cambio.sql  valute estere + tassi di cambio
-- 0004_fonte_deku_deals.sql  fonte Deku Deals
-- 0005_uscita_regionale.sql  uscite fisiche regionali
-- 0006_fonte_manuale.sql  fonti delle correzioni manuali (dati, non schema)
PRAGMA foreign_keys = ON;

CREATE TABLE fonte (
  fonte_id TEXT PRIMARY KEY,
  nome     TEXT NOT NULL,
  tipo     TEXT NOT NULL CHECK (tipo IN ('listino','statistica','censimento','catalogo')),
  url      TEXT,
  licenza  TEXT
);

CREATE TABLE costante (
  chiave TEXT PRIMARY KEY,
  valore TEXT NOT NULL,
  nota   TEXT
);

CREATE TABLE gioco (
  uid               TEXT PRIMARY KEY,
  piattaforma       TEXT NOT NULL CHECK (piattaforma IN ('nsw1','nsw2')),
  titolo            TEXT NOT NULL,
  titolo_norm       TEXT NOT NULL,
  editore           TEXT,
  data_uscita       TEXT,
  supporto          TEXT NOT NULL DEFAULT 'cartuccia'
                    CHECK (supporto IN ('cartuccia','digitale')),
  codice_nintendo   TEXT,
  cart_id           TEXT,
  regione_cartuccia TEXT,
  numero_catalogo   TEXT,
  edizione          TEXT,
  edizione_limitata INTEGER NOT NULL DEFAULT 0 CHECK (edizione_limitata IN (0,1)),
  regione_edizione  TEXT,
  boxart            TEXT,
  url_nintendo      TEXT,
  stato_identita    TEXT NOT NULL CHECK (stato_identita IN ('confermata','provvisoria')),
  identita_chiave   TEXT NOT NULL CHECK (identita_chiave IN ('codice','codice+data','ean','provvisoria')),
  extra_json        TEXT,
  CHECK (cart_id IS NULL OR cart_id GLOB 'LA-H-*-*'),
  CHECK (data_uscita IS NULL
         OR data_uscita GLOB '[0-9][0-9][0-9][0-9]'
         OR data_uscita GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
         OR data_uscita GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]')
);
-- Il codice Nintendo identifica il GIOCO (software), NON l'uscita (scatola): 6 codici sono
-- condivisi da 11 righe con date di uscita diverse (AFJWA -> Human: Fall Flat, Anniversary
-- Edition, Dream Collection). Un UNIQUE qui rifiuterebbe dati veri. L'uid distingue l'uscita
-- (vedi uid_da in scripts/importa.py); il codice RAGGRUPPA le uscite dello stesso gioco.
CREATE INDEX ix_gioco_codice ON gioco(piattaforma, codice_nintendo);

CREATE TABLE codice_a_barre (
  ean13        TEXT NOT NULL CHECK (length(ean13) = 13),
  gioco_uid    TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  fonte        TEXT REFERENCES fonte(fonte_id),
  data_lettura TEXT,
  PRIMARY KEY (ean13, gioco_uid)
);

CREATE TABLE osservazione (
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
  -- UNA osservazione corrente per (gioco,tipo,fonte): una lettura piu' recente SOSTITUISCE
  -- quella vecchia. `valore` NON e' nella chiave: con `valore` dentro, "stesso giorno,
  -- valore diverso" era una riga nuova invece di un aggiornamento, e la app faceva la media
  -- dei due mostrando un prezzo inesistente (misurato: 49,99 + 53,32 -> 51,66 EUR).
  UNIQUE (gioco_uid, tipo, fonte)
);

-- I prezzi superati non si perdono: si spostano qui. Il valore corrente e' in `osservazione`.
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

-- Lo storico e' chiuso per costruzione: ci entra solo un valore DIVERSO da quello corrente.
CREATE TRIGGER tr_osservazione_storico_diverso
BEFORE INSERT ON osservazione_storico
FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM osservazione o
             WHERE o.gioco_uid = NEW.gioco_uid AND o.tipo = NEW.tipo AND o.fonte = NEW.fonte
               AND o.valore IS NEW.valore)
BEGIN
  SELECT RAISE(ABORT, 'osservazione_storico: il valore coincide con quello corrente, non e'' storico');
END;

-- Ogni sostituzione archivia il valore precedente. Un UPSERT (`ON CONFLICT DO UPDATE`) FA
-- scattare un trigger AFTER UPDATE: verificato su questa versione di SQLite, quindi la
-- garanzia e' strutturale e non dipende dal codice dell'import.
CREATE TRIGGER tr_osservazione_archivia
AFTER UPDATE ON osservazione
FOR EACH ROW
WHEN OLD.valore IS NOT NEW.valore OR OLD.data_lettura IS NOT NEW.data_lettura
BEGIN
  INSERT OR IGNORE INTO osservazione_storico
    (gioco_uid,tipo,valore,valuta,fonte,data_lettura,n)
    VALUES (OLD.gioco_uid,OLD.tipo,OLD.valore,OLD.valuta,OLD.fonte,OLD.data_lettura,OLD.n);
END;

CREATE TABLE tiratura (
  gioco_uid TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  tipo      TEXT NOT NULL,
  quantita  INTEGER,
  PRIMARY KEY (gioco_uid, tipo)
);

CREATE TABLE titolo_alt (
  gioco_uid TEXT NOT NULL REFERENCES gioco(uid) ON DELETE CASCADE,
  titolo    TEXT NOT NULL,
  PRIMARY KEY (gioco_uid, titolo)
);

CREATE TABLE import_run (
  run_id     INTEGER PRIMARY KEY,
  iniziato_il TEXT NOT NULL,
  finito_il  TEXT,
  stato      TEXT NOT NULL CHECK (stato IN ('aperto','ok','interrotto')),
  fonte      TEXT
);

CREATE TABLE import_fase (
  run_id   INTEGER NOT NULL REFERENCES import_run(run_id),
  fase     TEXT NOT NULL,
  letti    INTEGER NOT NULL DEFAULT 0,
  scritti  INTEGER NOT NULL DEFAULT 0,
  scartati INTEGER NOT NULL DEFAULT 0,
  errore   TEXT,
  PRIMARY KEY (run_id, fase)
);

CREATE TABLE cambio (
  valuta       TEXT NOT NULL,
  base         TEXT NOT NULL DEFAULT 'EUR',
  tasso        REAL NOT NULL,
  fonte        TEXT NOT NULL,
  data_lettura TEXT NOT NULL,
  PRIMARY KEY (valuta, base)
);

CREATE TABLE cambio_storico (
  valuta       TEXT NOT NULL,
  base         TEXT NOT NULL,
  tasso        REAL NOT NULL,
  fonte        TEXT NOT NULL,
  data_lettura TEXT NOT NULL,
  archiviato_il TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (valuta, base, tasso, data_lettura)
);

CREATE TRIGGER tr_cambio_aggiorna
AFTER UPDATE ON cambio
FOR EACH ROW
WHEN OLD.tasso IS NOT NEW.tasso OR OLD.data_lettura IS NOT NEW.data_lettura
BEGIN
  INSERT OR IGNORE INTO cambio_storico(valuta, base, tasso, fonte, data_lettura)
    VALUES (OLD.valuta, OLD.base, OLD.tasso, OLD.fonte, OLD.data_lettura);
END;


-- Le uscite fisiche regionali da nswitch-db (migrazione 0005): la dimensione
-- «uscita regionale», agganciata per cart_id. Vedi db/migrazioni/0005 per il perche'.
CREATE TABLE uscita_regionale (
  cart_id         TEXT NOT NULL,
  regione         TEXT NOT NULL,
  edizione        TEXT,
  numero_lp       TEXT,
  stato           TEXT NOT NULL CHECK (stato IN ('rilasciata','annunciata')),
  supporto        TEXT NOT NULL,
  data_uscita     TEXT,
  publisher       TEXT,
  chiave_naturale TEXT NOT NULL,
  fonte           TEXT NOT NULL REFERENCES fonte(fonte_id),
  data_lettura    TEXT,
  PRIMARY KEY (cart_id, regione, chiave_naturale)
);
CREATE INDEX ix_uscita_cart ON uscita_regionale(cart_id);
CREATE INDEX ix_uscita_regione ON uscita_regionale(regione);

-- Le fonti delle correzioni manuali (migrazione 0006): senza queste righe un
-- osservazione manuale violerebbe la FOREIGN KEY `osservazione.fonte -> fonte`.
INSERT OR IGNORE INTO fonte(fonte_id, nome, tipo, url, licenza)
  VALUES('manuale', 'Correzione manuale', 'catalogo', NULL, 'opera dell''autore');
INSERT OR IGNORE INTO fonte(fonte_id, nome, tipo, url, licenza)
  VALUES('manuale_prezzo', 'Prezzo segnalato a mano', 'listino', NULL, 'opera dell''autore');

PRAGMA user_version = 6;
