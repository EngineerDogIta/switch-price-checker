-- 0004_fonte_deku_deals.sql
-- RISCRIVE-DATI: fonte.nome, fonte.url
--
-- La fonte `deku_deals` era registrata come «eShop Nintendo» con l'URL di Nintendo.
-- E' falso due volte, e la falsita' arrivava fino all'utente:
--   (a) `deku_deals` NON e' l'eShop: e' un aggregatore di prezzi (Deku Deals), che
--       raccoglie anche i prezzi dei RIVENDITORI;
--   (b) il prezzo che quella fonte alimenta per i giochi di questo catalogo e' il
--       LISTINO CARTUCCIA (`listino_card`), non il prezzo digitale dell'eShop.
-- L'utente ha letto «29,90 € · eShop Nintendo» sulla scheda di Minecraft e ha
-- concluso che l'app gli stesse mostrando il prezzo DIGITALE: 29,90 è invece il
-- `listino_fisico` (il digitale è 29,99).
--
-- Il nome si allinea all'identificatore tecnico della fonte (`deku_deals`): e' la sua
-- VERA origine, non contiene «eShop»/«store»/«negozio», e non e' prescrittivo.
-- L'URL va alla fonte reale, non al sito della casa produttrice.
--
-- PERCHE' NON SI USA IL NOME PER L'ETICHETTA VISIBILE. Il nome della fonte resta un
-- dato del DB e non viene letto dall'app (verificato: 0 letture di `fonte.nome` in
-- app/ e scripts/). La parola che l'utente LEGGE la decide `app.js`, e li' la scelta
-- e' la NATURA del numero — «Listino cartuccia» in lista e in scheda — perche' la
-- stessa fonte alimenta anche una statistica di negozio (`minimo_negozio_oggi`), e
-- chiamare «Listino cartuccia» un prezzo di negozio sarebbe un secondo errore.

UPDATE fonte
   SET nome = 'deku_deals',
       url  = 'https://www.dekudeals.com/'
 WHERE fonte_id = 'deku_deals';

PRAGMA user_version = 4;
