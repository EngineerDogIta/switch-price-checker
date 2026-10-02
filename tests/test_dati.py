"""Test di regressione sui DATI del catalogo (non sul codice).

Il catalogo e' cresciuto da 1839 a 2911 giochi con l'import dei titoli fisici
europei (r/NSCollectors) e dei barcode europei (CeX Italia). Questi test
fissano le proprieta' che il gate controlla, cosi' una regressione silenziosa
— per esempio un merge che riporta il catalogo a essere solo americano —
viene individuata a livello di dati prima che il gate la veda.

data/catalogo.json e' un dato rigenerabile, NON versionato (vedi .gitignore):
su un clone fresco i test vengono saltati, non falliscono.
"""
import json
import os
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGO = os.path.join(BASE, "data", "catalogo.json")
CATALOGO_PRESENTE = os.path.exists(CATALOGO)

# Un prefisso Nintendo e' "europeo" quando l'ottava cifra (indice 7) e' 2 o 4:
# 00454964xxxxx (EU) / 00454962xxxxx (EU) contro 00454965xxxxx (US).
EU_7 = "24"
US_7 = "5"

# I due EAN che hanno originato tutto il lavoro: la scatola italiana e quella
# americana dello stesso gioco. Se il merge ne perde uno, Mario Tennis Aces
# torna a essere invisibile a una delle due regioni.
MTA_EU = "0045496422004"
MTA_US = "0045496592639"


def _righe():
    with open(CATALOGO, encoding="utf-8") as f:
        return json.load(f)["righe"]


@unittest.skipUnless(CATALOGO_PRESENTE, "data/catalogo.json assente (dato non versionato)")
class TestCatalogoDati(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.righe = _righe()

    def test_catalogo_almeno_2500_giochi(self):
        """Il catalogo ha assorbito l'import fisico: la soglia e' piu' stretta di
        quella del gate (MIN_NSW1=500) per accorgersi se l'import si svuota."""
        self.assertGreaterEqual(len(self.righe), 2500)

    def test_ogni_gioco_con_listini_ha_un_ancora(self):
        """L'invariante che il gate controlla, ma verificato a livello di dati:
        un gioco con listini FISICI ma ancora=None significa calcolo rotto.

        Il controllo e' ristretto ai listini FISICI: da quando l'ancora e' la media
        dei soli listini fisici, gli 11 giochi con SOLO listino digitale hanno ancora
        None ed e' corretto (nessuna edizione fisica documentata)."""
        senza = [g["id"] for g in self.righe
                 if any(l["tipo"] == "listino_fisico" for l in g.get("listini") or [])
                 and g["ancora"] is None]
        self.assertEqual(senza, [], f"{len(senza)} giochi con listini fisici e ancora=None")

    def test_mario_tennis_aces_ha_entrambi_i_barcode(self):
        """Il caso che ha originato tutto il lavoro: la scatola italiana (EU) e
        quella americana (US) convivono sullo stesso titolo."""
        mta = [g for g in self.righe if g["titolo"].strip() == "Mario Tennis Aces"]
        self.assertEqual(len(mta), 1, "Mario Tennis Aces non e' univoco nel catalogo")
        barcode = set(mta[0].get("barcode", []))
        self.assertIn(MTA_EU, barcode, "manca il barcode europeo (scatola italiana)")
        self.assertIn(MTA_US, barcode, "manca il barcode americano")

    def test_almeno_50_barcode_nintendo_europei(self):
        """I barcode europei non devono sparire: senza, le scatole italiane
        restano invisibili anche se il resto del catalogo e' a posto."""
        eu = [e for g in self.righe for e in g.get("barcode", [])
              if e.startswith("0045496") and len(e) > 7 and e[7] in EU_7]
        self.assertGreaterEqual(len(set(eu)), 50)

    def test_nessuna_piattaforma_non_mappata(self):
        """Una piattaforma 'non-mappato*' e' un errore di import: il gate la
        rifiuta, e qui si vede da dove arriva."""
        cattive = [g["id"] for g in self.righe
                   if str(g.get("piattaforma", "")).startswith("non-mappato")]
        self.assertEqual(cattive, [], f"piattaforme non mappate: {cattive[:5]}")

    def test_i_importati_non_hanno_prezzi_inventati(self):
        """I giochi importati da r/NSCollectors (hanno un Cart ID) non portano
        listini. Se un importato non ha listini, l'ancora DEVE essere None:
        un'ancora senza listini sarebbe un prezzo inventato."""
        inventati = [g["id"] for g in self.righe
                     if g.get("cart_id") and not g.get("listini") and g["ancora"] is not None]
        self.assertEqual(inventati, [], f"{len(inventati)} importati con ancora senza listini")

    def test_i_barcode_nintendo_sono_eu_e_us(self):
        """Dopo il merge il catalogo ha ENTRAMBE le regioni: un catalogo solo
        americano (us>0, eu==0) e' la regressione da intercettare."""
        nint = [e for g in self.righe for e in g.get("barcode", [])
                if e.startswith("0045496") and len(e) > 7]
        eu = sum(1 for e in nint if e[7] in EU_7)
        us = sum(1 for e in nint if e[7] == US_7)
        self.assertGreater(len(nint), 0, "nessun barcode Nintendo nel catalogo")
        self.assertGreater(eu, 0, "nessun barcode Nintendo europeo: merge CeX fallito")
        self.assertGreater(us, 0, "nessun barcode Nintendo americano: merge fallito")


@unittest.skipUnless(CATALOGO_PRESENTE, "data/catalogo.json assente (dato non versionato)")
class TestCasiDellUtente(unittest.TestCase):
    """I due EAN che l'utente ha realmente in mano, misurati il 2026-10-02.

    Sono il criterio di chiusura del lavoro sugli EAN: se uno dei due torna a essere
    irriconoscibile, la correzione e' regredita — e questo test lo dice subito, senza
    dover riaprire la diagnosi.
    """

    @classmethod
    def setUpClass(cls):
        cls.righe = _righe()
        cls.per_uid = {g["id"]: g for g in cls.righe}

    def test_zelda_tears_ha_l_ean_italiano(self):
        """`nsw1:AXN7A` aveva `barcode: []` mentre il suo EAN viveva sulla riga gemella
        `nsw1:ean:0045496905736`. La scatola IT e' `0045496478759`, e ora c'e'.

        Il test NON fallisce se la riga porta anche una variante: sono due scatole
        italiane dello stesso titolo, e il merge insiemistico le tiene entrambe.
        """
        g = self.per_uid.get("nsw1:AXN7A")
        self.assertIsNotNone(g, "nsw1:AXN7A non e' piu' nel catalogo")
        self.assertIn("0045496478759", g["barcode"])

    def test_super_smash_ultimate_ha_i_quattro_ean(self):
        """PROVATO il 2026-10-02: sul catalogo c'erano `0045496422899` (UK), `0045496423872`
        e `0045496592998`. `0045496422882` (la scatola IT) NON era in nessuna fonte in casa,
        e questo test lo VINCOLAVA a restare fuori — perche' un codice scritto a mano senza
        fonte e' il tipo di dato che questo repo ha gia' pagato.

        ORA C'E', e non e' scritto a mano: viene da una FOTO DELL'UTENTE del retro della
        scatola (`HAC-P-AAABA`, `TRA-HAC-AAABA-ITA`, «0 45496 42288 2»), ed e' l'EAN della
        scatola italiana che l'utente ha in mano. La provenienza sta in `data/modifiche/`,
        non nel canonico, di proposito: il canonico contiene il DATO, la storia sta altrove
        (`AGENTS.md`: «data/canonico/ non legge quella cartella»).

        Il test NON e' stato cancellato: e' stato RIBALTATO. Prima difendeva l'ASSENZA, ora
        difende la PRESENZA. La ragione e' la stessa — che il valore non nasca e non sparisca
        senza che nessuno se ne accorga. E l'anagrafica si RIGENERA da `arricchisci.py`:
        senza questo test, un valore che non viene da una fonte in casa si perde in silenzio
        alla prima passata, e la scatola italiana torna invisibile.
        """
        g = self.per_uid.get("nsw1:AAABA")
        self.assertIsNotNone(g, "nsw1:AAABA non e' piu' nel catalogo")
        self.assertEqual(g["barcode"], ["0045496422899", "0045496423872",
                                        "0045496592998", "0045496422882"])
        self.assertIn("0045496422882", g["barcode"],
                      "l'EAN della scatola IT (foto dell'utente) e' sparito: l'anagrafica "
                      "si rigenera, e un valore senza fonte in casa va difeso da un test")

    def test_un_ean_non_vive_su_due_righe_diverse(self):
        """Un codice agganciato a due righe e' un'identita' decisa a meta': la riga doppia
        `nsw1:tmp:…` non deve ricevere gli EAN della riga confermata. Misurato: prima della
        guardia su `stato_identita`, 187 EAN vivevano su piu' righe dello stesso gruppo."""
        per_ean = {}
        for g in self.righe:
            for e in g.get("barcode", []):
                per_ean.setdefault(e, []).append(g["id"])
        # gli EAN condivisi legittimi esistono (lo stesso codice su nsw1 e nsw2, 50 casi):
        # qui si controlla il caso che NON deve esistere, due righe TUTTE DUE confermate
        # sullo STESSO titolo normalizzato.
        confermate = {u: g for u, g in self.per_uid.items() if g.get("stato_identita") == "confermata"}
        sospette = []
        for e, uids in per_ean.items():
            titoli = {confermate[u]["titolo_norm"] for u in uids if u in confermate}
            if len(titoli) > 1:
                sospette.append((e, sorted(uids)))
        self.assertEqual(sospette, [],
                         f"{len(sospette)} EAN su due titoli diversi: {sospette[:3]}")


@unittest.skipUnless(CATALOGO_PRESENTE, "data/catalogo.json assente (dato non versionato)")
class TestCifraDelReadme(unittest.TestCase):
    """La cifra del README si CONFRONTA col payload, non si ricorda.

    PERCHE' ESISTE. Il README dichiarava «il 31,5% del catalogo (919 giochi su 2919)» — la
    cifra del ciclo SQLite, invecchiata di un ciclo intero mentre il payload ne serviva
    1988. Una cifra scritta a mano invecchia e diventa falsa senza che nulla lo segnali, e
    in questo repo l'ha gia' fatto due volte (il messaggio dell'app diceva «~470 titoli su
    ~2000»).
    """

    def test_la_cifra_del_readme_e_quella_del_payload(self):
        letto = open(os.path.join(BASE, "README.md"), encoding="utf-8").read()
        righe = _righe()
        con_ean = sum(1 for g in righe if g.get("barcode"))
        atteso = f"{con_ean} giochi su {len(righe)}"
        self.assertIn(atteso, letto,
                      f"il README non dichiara la copertura misurata nel payload ({atteso})")
        # e la percentuale, con UNA cifra decimale, come la scrive il README
        import re as _re
        pct = _re.search(r"copre il ([\d,]+)% del catalogo", letto)
        self.assertIsNotNone(pct, "il README non dichiara piu' la percentuale di copertura")
        misurata = 100.0 * con_ean / len(righe)
        self.assertEqual(pct.group(1), f"{misurata:.1f}".replace(".", ","),
                         "la percentuale del README non e' quella del payload")

    def test_le_scatole_europee_dichiarate_sono_quelle_del_payload(self):
        """La cifra che conta davvero per l'utente: le scatole Nintendo EU. Il README la
        nomina accanto al totale, o il totale (fatto di EAN di terze parti) e' una cifra
        che rassicura a sproposito."""
        letto = open(os.path.join(BASE, "README.md"), encoding="utf-8").read()
        # il numero che l'app mostra e che l'utente puo' verificare sono i GIOCHI con almeno
        # una scatola europea, non le occorrenze: due scatole dello stesso titolo sono un
        # gioco solo, e contarle due volte gonfierebbe la cifra che dichiara il README.
        eu = [g for g in _righe()
              if any(e.startswith("0045496") and len(e) > 7 and e[7] in EU_7
                     for e in g.get("barcode", []))]
        self.assertIn(f"{len(eu)} giochi hanno una scatola", letto,
                      f"il README non dichiara i {len(eu)} giochi con una scatola Nintendo europea")


if __name__ == "__main__":
    unittest.main()
