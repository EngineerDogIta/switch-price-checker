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


if __name__ == "__main__":
    unittest.main()
