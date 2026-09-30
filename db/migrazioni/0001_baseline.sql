-- db/migrazioni/0001_baseline.sql
-- Schema canonico del catalogo Switch. Ogni migrazione successiva e' 0002_*.sql ecc.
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
  UNIQUE (gioco_uid, tipo, fonte, data_lettura, valore)
);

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

PRAGMA user_version = 1;
