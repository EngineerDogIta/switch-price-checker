-- 0006_fonte_manuale.sql
-- Le FONTI delle correzioni manuali, cosi' un dato inserito a mano porta con se'
-- la propria provenienza come qualunque altro numero del catalogo.
--
-- PERCHE' SERVE UNA MIGRAZIONE. `osservazione.fonte` ha una FOREIGN KEY verso
-- `fonte(fonte_id)` (0001_baseline.sql): senza una riga in `fonte`, un'osservazione
-- manuale e' rifiutata dal DB. Il flusso PR controllato (data/modifiche/*.json)
-- scrive correzioni che devono poter entrare nel catalogo senza eludere il vincolo.
--
-- DUE FONTI, NON UNA. `manuale` copre i fatti di catalogo (editore, data di uscita,
-- cart_id, edizione) e i barcode; `manuale_prezzo` copre le osservazioni di prezzo
-- (listini e statistiche). Tenerle distinte permette al gate e alle query di dire da
-- dove viene un numero: un listino corretto a mano non e' un listino letto da una
-- fonte, e l'app deve poterlo raccontare.
--
-- INSERT OR IGNORE additivo: nessun dato esistente riscritto, nessun RISCRIVE-DATI.
-- Le due righe sono idempotenti anche se la migrazione venisse rieseguita da un DB
-- gia' a user_version 6.

INSERT OR IGNORE INTO fonte(fonte_id, nome, tipo, url, licenza)
  VALUES('manuale', 'Correzione manuale', 'catalogo', NULL, 'opera dell''autore');

INSERT OR IGNORE INTO fonte(fonte_id, nome, tipo, url, licenza)
  VALUES('manuale_prezzo', 'Prezzo segnalato a mano', 'listino', NULL, 'opera dell''autore');

PRAGMA user_version = 6;
