"""Le righe gemelle `:ean:` — la fusione che non perde nulla.

IL DIFETTO, misurato su `main` il 2026-10-02: cinque giochi compaiono DUE volte nella
lista di ricerca. Una riga porta il codice Nintendo (`nsw1:ARGTA`, `cart_id
LA-H-ARGTA-EUR`), l'altra porta un'identita' EAN (`nsw1:ean:0045496596880`). Le due righe
hanno `titolo_norm` DIVERSO — e' per questo che la fusione per titolo di `unisci()` non le
aveva mai unite: la riga EAN era nata da un import che aveva tolto la parola di piattaforma
dal titolo (`sports` contro `nintendo switch sports`).

PERCHE' NON BASTA CANCELLARE LA RIGA «DUPLICATA». Il gemello `:ean:` NON e' vuoto: porta
la boxart, l'`url_nintendo`, EAN che l'altra riga non ha, e — nei casi peggiori — TUTTI i
prezzi. Un rimedio che scarta la riga passa quasi tutti i test e fa sparire dati veri. La
fusione deve SPOSTARE, non buttare.

Le proprieta' che questi test difendono, in ordine di importanza:
  1. nessun EAN si perde (l'unione delle due righe sopravvive);
  2. nessun prezzo si perde (i `(tipo, fonte)` dei prezzi restano tutti);
  3. le righe `:ean:` che duplicavano non esistono piu' (il difetto e' chiuso);
  4. nessun evento VIVO del log prezzi punta a un uid che non esiste piu' (orfano silenzioso).

Il test 1 e' il piu' importante: un rimedio aggressivo passa gli altri tre e sbaglia i dati.
"""
import json
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from join import chiave_piattaforma, chiave_titolo_base            # noqa: E402

CATALOGO = os.path.join(BASE, "data", "catalogo.json")
LOG = os.path.join(BASE, "data", "canonico", "prezzi", "prezzi-2026.ndjson")
CORRENTE = os.path.join(BASE, "data", "canonico", "prezzi", "prezzi_corrente.json")
PRESENTE = os.path.exists(CATALOGO)

# I cinque casi misurati. La riga a destra DEVE sopravvivere (ha il codice Nintendo);
# quella a sinistra e' la gemella che si fonde.
GEMELLE = {
    "nsw1:ean:0045496596880": "nsw1:ARGTA",   # Everybody 1-2-Switch!
    "nsw1:ean:0045496598075": "nsw1:AS8SA",   # Nintendo Switch Sports
    "nsw1:ean:0045496905736": "nsw1:AXN7A",   # Zelda: Tears of the Kingdom
    "nsw1:ean:0810023035664": "nsw1:AW7CA",   # Trails of Cold Steel IV
    "nsw1:ean:0810023037682": "nsw1:A5ELA",   # Trails to Azure
}


def _righe():
    with open(CATALOGO, encoding="utf-8") as f:
        return json.load(f)["righe"]


def _eventi():
    with open(LOG, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def _gemelle_per_chiave(righe):
    """Le righe `:ean:` che duplicano un gioco GIa' presente CON codice, stessa piattaforma.

    Il criterio e' quello dell'aggancio (`chiave_piattaforma` + `chiave_titolo_base`), non
    il titolo esatto: i titoli DIFFERISCONO, ed e' la ragione per cui il difetto esiste.
    """
    import collections
    ean_rows = [g for g in righe if ":ean:" in g["id"]]
    coded = [g for g in righe if ":ean:" not in g["id"]]
    idx = collections.defaultdict(list)
    for g in coded:
        idx[(g["piattaforma"], chiave_piattaforma(g["titolo_norm"]))].append(g)
        idx[(g["piattaforma"], chiave_titolo_base(g["titolo_norm"]))].append(g)
    out = {}
    for e in ean_rows:
        for k in (chiave_piattaforma(e["titolo_norm"]), chiave_titolo_base(e["titolo_norm"])):
            c = idx.get((e["piattaforma"], k))
            if c:
                out[e["id"]] = c[0]
                break
    return out


@unittest.skipUnless(PRESENTE, "data/catalogo.json assente (dato non versionato)")
class TestNessunDatoSiPerdeNellaFusione(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.righe = _righe()
        cls.per_id = {g["id"]: g for g in cls.righe}
        cls.eventi = _eventi()

    def test_nessun_ean_si_perde(self):
        """IL TEST CHE VALE PIU' DI TUTTI. La riga che sopravvive deve portare l'unione
        degli EAN delle due. Qui l'atteso e' dichiarato: sono i codici misurati il
        2026-10-02, e `0045496596880`/`0045496905736` sono quelli che si perderebbero
        scartando la riga gemella."""
        attesi = {
            "nsw1:ARGTA": "0045496596880",                    # Everybody 1-2-Switch!
            "nsw1:AXN7A": "0045496905736",                    # Zelda TotK
            "nsw1:A5ELA": "0810023037682",                    # Trails to Azure
            "nsw1:AW7CA": "0810023035664",                    # Trails of Cold Steel IV
        }
        for uid, ean in attesi.items():
            with self.subTest(uid=uid):
                g = self.per_id.get(uid)
                self.assertIsNotNone(g, f"{uid} non e' nel catalogo")
                self.assertIn(ean, g["barcode"],
                              f"{uid}: l'EAN {ean} della riga gemella e' sparito")

    def test_nessun_prezzo_si_perde(self):
        """I prezzi della riga gemella devono restare. `Nintendo Switch Sports`
        (`nsw1:AS8SA`) non aveva NESSUN evento: tutto il suo prezzo viveva sulla gemella,
        quindi senza lo spostamento quel gioco resterebbe senza cifre."""
        vivi = [e for e in self.eventi if e.get("evento") != "superato"]
        per_uid = {}
        for e in vivi:
            per_uid.setdefault(e["uid"], set()).add((e["tipo"], e["fonte"]))
        for gemella, sopravvive in GEMELLE.items():
            with self.subTest(uid=sopravvive):
                attesi = per_uid.get(gemella, set())      # i (tipo,fonte) della riga fusa
                if not attesi:
                    continue
                avuti = per_uid.get(sopravvive, set())
                mancanti = attesi - avuti
                self.assertEqual(mancanti, set(),
                                 f"{sopravvive}: prezzi della riga gemella {gemella} persi: {mancanti}")

    def test_le_righe_gemelle_non_esistono_piu(self):
        """Il difetto e' chiuso quando il gioco NON compare due volte. Questi 5 uid
        devono essere assenti dal catalogo.

        `assertIsNone(get(...))` e non `assertNotIn(uid, per_id)`: quel secondo stampa
        l'INTERO catalogo nel messaggio di errore (23 MB di output) e rende il fallimento
        illeggibile proprio quando serve."""
        for gemella in GEMELLE:
            with self.subTest(uid=gemella):
                self.assertIsNone(self.per_id.get(gemella),
                                  f"{gemella} esiste ancora: il gioco compare due volte")


@unittest.skipUnless(PRESENTE, "data/catalogo.json assente (dato non versionato)")
class TestNessunOrfanoNelLogPrezzi(unittest.TestCase):
    """Una fusione che rimuove righe lascia eventi che nominano uid inesistenti. Se non
    sono marcati `superato`, il fold li ignora ma il log MENTE — ed e' la stessa famiglia
    del difetto gia' pagato («nessun figlio senza padre»). Oggi `verify.py` non lo guarda."""

    def test_ogni_evento_vivo_punta_a_un_uid_esistente(self):
        ids = {g["id"] for g in _righe()}
        orfani = sorted({e["uid"] for e in _eventi()
                         if e.get("evento") != "superato" and e["uid"] not in ids})
        self.assertEqual(orfani, [],
                         f"{len(orfani)} eventi VIVI puntano a uid che non esistono piu': "
                         f"{orfani[:5]} — vanno marcati `superato`")


@unittest.skipUnless(PRESENTE, "data/catalogo.json assente (dato non versionato)")
class TestNessunDuplicatoVisibile(unittest.TestCase):
    """Il conteggio che misura il lavoro, e che il gate deve stampare: 164 righe `:ean:`,
    di cui 5 duplicavano (ora 0) e 159 sono giochi DISTINTI (digital-only, senza codice
    Nintendo) che NON vanno toccati."""

    def test_nessuna_riga_ean_duplica_un_gioco_con_codice(self):
        righe = _righe()
        dup = _gemelle_per_chiave(righe)
        sospette = {k: v["id"] for k, v in dup.items()}
        self.assertEqual(sospette, {},
                         f"{len(sospette)} righe `:ean:` duplicano un gioco gia' presente: {sospette}")

    def test_le_righe_ean_legittime_restano(self):
        """Il rimedio NON deve svuotare la classe: delle 164 righe `:ean:`, la stragrande
        maggioranza sono giochi che il catalogo ha SOLO cosi' (digital-only, nessun codice
        Nintendo). Se il numero crolla, il rimedio ha cancellato dati buoni."""
        righe = _righe()
        n_ean = sum(1 for g in righe if ":ean:" in g["id"])
        self.assertGreaterEqual(n_ean, 150,
                                f"rimaste {n_ean} righe `:ean:`: erano 164, e 159 sono legittime")


if __name__ == "__main__":
    unittest.main()
