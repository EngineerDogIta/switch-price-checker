"""Le uscite fisiche di Deku create dagli overlay: nessun duplicato, e il gate deve passare.

IL RISCHIO, ed e' il motivo per cui questi test esistono. Le 196 uscite arrivano da
`data/modifiche/*.json` con `"nuovo": true`. Un overlay `nuovo` puo': creare un gioco che ha gia'
il suo omonimo in catalogo (DUPLICATO), creare un gioco `cartuccia` senza `prova_fisico` (il gate
lo rifiuta), o portare un prezzo senza provenienza.

Misurato il 2026-10-01: 2919 giochi di catalogo + 196 uscite = 3115; `prova_fisico` =
`deku_deals:cartuccia` su 196; identita' `provvisoria` da 398 a 594.
"""
import collections
import json
import os
import re
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODIFICHE = os.path.join(BASE, "data", "modifiche")
CATALOGO = os.path.join(BASE, "data", "catalogo.json")


def _overlay_nuovi():
    """(percorso, dati) degli overlay con `"nuovo": true`."""
    out = []
    if not os.path.isdir(MODIFICHE):
        return out
    for nome in sorted(os.listdir(MODIFICHE)):
        if not nome.endswith(".json") or nome.startswith("_") or nome == "schema.json":
            continue
        with open(os.path.join(MODIFICHE, nome), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("nuovo"):
            out.append((os.path.join(MODIFICHE, nome), d))
    return out


def _norm(titolo):
    return re.sub(r"[^a-z0-9]+", " ", titolo.lower()).strip()


class TestUsciteNuove(unittest.TestCase):

    def test_ogni_uscita_nuova_dichiara_la_prova(self):
        """Senza `prova_fisico` il gioco e' `cartuccia` per dichiarazione e non per evidenza:
        `db.py health` lo segnala ROSSO. La prova e' un vocabolario chiuso."""
        for p, d in _overlay_nuovi():
            prova = (d["modifiche"].get("gioco") or {}).get("prova_fisico")
            self.assertIn(prova, ("nintendo_eu:gamecard", "censimento", "barcode",
                                  "listino_fisico", "deku_deals:cartuccia", "codice"),
                          f"{os.path.basename(p)}: prova {prova!r} fuori vocabolario")

    def test_ogni_uscita_nuova_porta_la_provenienza(self):
        """`deku.json` non ha codice ne' EAN: lo `slug` e' l'unico riferimento esterno, e senza di
        esso il prezzo nel DB non e' verificabile risalendo alla fonte."""
        for p, d in _overlay_nuovi():
            # `dato` e' una CHIAVE di 'modifiche', NON un'osservazione: fra le osservazioni
            # finirebbe in una media, e un prezzo di fonte non e' una media.
            src = d["modifiche"].get("dato")
            self.assertIsInstance(src, dict,
                                  f"{os.path.basename(p)}: manca il 'dato' di provenienza")
            self.assertTrue(src.get("slug"), f"{os.path.basename(p)}: 'dato' senza slug")
            self.assertEqual(src.get("fonte"), "deku_deals")
            tipi = {o.get("tipo") for o in (d["modifiche"].get("osservazioni") or [])}
            self.assertNotIn("dato", tipi, f"{os.path.basename(p)}: 'dato' fra le osservazioni")

    def test_l_uid_e_provvisorio_e_il_titolo_normalizzato(self):
        """`test_nonperdita` ammette il titolo SOLO nel ripiego `tmp:`. La forma e' quella."""
        for p, d in _overlay_nuovi():
            self.assertRegex(d["uid"], r"^nsw[12]:tmp:", os.path.basename(p))

    def test_nessun_duplicato_fra_le_uscite_nuove(self):
        """Due overlay che creano lo stesso uid farebbero fallire l'import (uid e' la PK), ma un
        duplicato puo' nascondersi dietro due SCRITTURE diverse dello stesso titolo: e' il caso
        che l'utente ha chiesto di evitare."""
        # Si raccoglie per CHIAVE e si pretende un solo titolo per chiave: confrontare i titoli
        # a coppie farebbe scattare il test di ogni titolo contro se stesso (verificato).
        titoli = [d["modifiche"]["gioco"]["titolo"] for _, d in _overlay_nuovi()]
        self.assertEqual(len(titoli), len(set(titoli)), "due uscite nuove con lo stesso titolo")
        visti = collections.defaultdict(set)
        for t in titoli:
            for chiave in (_norm(t), _norm(t).replace(" ", ""), " ".join(sorted(_norm(t).split()))):
                visti[chiave].add(t)
        collisioni = {k: sorted(v) for k, v in visti.items() if len(v) > 1}
        self.assertEqual(collisioni, {},
                         f"titoli diversi che collassano sulla stessa chiave: {collisioni}")

    def test_nessuna_uscita_nuova_duplica_un_gioco_esistente(self):
        """Il controllo che vale davvero: l'uscita nuova non deve collidere con un gioco GIA' nel
        catalogo esportato, ne' per titolo esatto, ne' per chiave di piattaforma, ne' per chiave
        di scrittura."""
        if not os.path.exists(CATALOGO):
            self.skipTest("data/catalogo.json assente: esegui scripts/esporta.py")
        with open(CATALOGO, encoding="utf-8") as f:
            catalogo = json.load(f)["righe"]
        esistenti = {g["id"] for g in catalogo}
        norm = collections.defaultdict(set)
        for g in catalogo:
            t = g["titolo_norm"]
            norm[_norm(t)].add(g["id"])
            norm[_norm(t).replace(" ", "")].add(g["id"])
            norm[" ".join(sorted(_norm(t).split()))].add(g["id"])
            norm[_norm(t).replace(" nintendo switch", "").replace(" switch", "").strip()].add(g["id"])
        for p, d in _overlay_nuovi():
            uid = d["uid"]
            if uid in esistenti:
                continue                      # gia' applicata: e' nel catalogo, ed e' corretta
            titolo = d["modifiche"]["gioco"]["titolo"]
            t = _norm(titolo)
            for chiave in (t, t.replace(" ", ""), " ".join(sorted(t.split())),
                           t.replace(" nintendo switch", "").replace(" switch", "").strip()):
                altri = norm.get(chiave, set()) - {uid}
                self.assertEqual(altri, set(),
                                 f"{os.path.basename(p)}: «{titolo}» colliderebbe con "
                                 f"{sorted(altri)}: sarebbe un duplicato")


if __name__ == "__main__":
    unittest.main()
