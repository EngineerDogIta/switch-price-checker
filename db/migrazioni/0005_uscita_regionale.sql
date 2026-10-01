-- 0005_uscita_regionale.sql
-- Le USCITE FISICHE REGIONALI da nswitch-db, agganciate per `cart_id`.
--
-- PERCHE' UNA TABELLA E NON DUE COLONNE SUL GIOCO. Un gioco ha piu' uscite regionali
-- dello stesso codice: Minecraft e' LA-H-AEUCA-EUR (EU e AUS), -JPN (JP e KOR) e
-- -USA (US). Sono la «variante per regione» che l'utente vuole vedere in scheda; su
-- una sola colonna se ne perderebbe la maggior parte.
--
-- LA CHIAVE E' `cart_id`, NON `uid`. Misurato: un `cart_id` puo' appartenere a 2 giochi
-- (`LA-H-A3NXA-EUR` -> due Koh-Lanta distinti). Il legame e' quindi per `cart_id`: la
-- tabella e' la dimensione «uscita regionale», e l'app la raggiunge da `gioco.cart_id`.
-- La join e' verificata al 100%: 2355/2355 dei giochi con un `cart_id`.
--
-- LA PK INCLUDE `chiave_naturale`: senza, si perdono righe. Misurato sulla fonte:
-- 3 duplicati su (cart_id, id_regione) e 2 su (cart_id, id_regione, edizione_info).
-- `chiave_naturale` e' la chiave della fonte e identifica la RIGA, non il prodotto:
-- 0 duplicati su (cart_id, regione, chiave_naturale) — verificato sulle 9463 righe.
--
-- LA PROVENIENZA E' UNA DIMENSIONE, non un dettaglio: ogni riga porta `fonte` e
-- `data_lettura`, cosi' un fatto regionale e' verificabile da solo.

CREATE TABLE uscita_regionale (
  cart_id         TEXT NOT NULL,
  regione         TEXT NOT NULL,          -- EU / AUS / JP / US / KOR / CHT / ASI / CHN
  edizione        TEXT,                   -- edizione_info: Standard / Deluxe / Limited / ...
  numero_lp       TEXT,                   -- 'LRG #054' / 'SuRG #129' — tirature numerate (645)
  stato           TEXT NOT NULL CHECK (stato IN ('rilasciata','annunciata')),
  supporto        TEXT NOT NULL,          -- solo 'Cartuccia fisica': il filtro e' a monte
  data_uscita     TEXT,
  publisher       TEXT,
  chiave_naturale TEXT NOT NULL,          -- chiave della fonte: nessuna riga persa
  fonte           TEXT NOT NULL REFERENCES fonte(fonte_id),
  data_lettura    TEXT,
  PRIMARY KEY (cart_id, regione, chiave_naturale)
);

-- La fonte nuova. INSERT additivo: nessun dato esistente riscritto, quindi nessun
-- RISCRIVE-DATI. Il nome non si mostra mai all'utente (l'app non legge `fonte.nome`:
-- 0 letture verificate): serve alla diagnostica.
INSERT INTO fonte(fonte_id, nome, tipo, url, licenza)
  VALUES('nswitch_db', 'nswitch-db', 'catalogo', NULL, 'dati curati dal repository dell''utente');

CREATE INDEX ix_uscita_cart ON uscita_regionale(cart_id);
CREATE INDEX ix_uscita_regione ON uscita_regionale(regione);

PRAGMA user_version = 5;
