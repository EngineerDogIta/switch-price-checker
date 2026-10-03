#!/usr/bin/env python3
"""Legge il censimento delle uscite FISICHE r/NSCollectors (Switch Physical Release
Summary) e ne estrae il foglio EUR in data/fonti/nscollectors.json.

Il file NON contiene codici a barre (verificato su tutti i 27 fogli): serve ad
AGGIUNGERE GIOCHI, non codici. Per gli EAN europei si usa scripts/fetch_cex.py.

Legge l'xlsx direttamente (e' uno zip di XML): nessuna dipendenza, solo stdlib.

Colonne del foglio EUR (intestazione riga 3, dati dalla riga 5):
  A Game Title | B Region | C Release Date | D Cart ID | E Publisher
  F LP # | G Edition Info | H Other Info | I Verified By
"""
import datetime
import html
import json
import os
import re
import time
import unicodedata
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORGENTE = os.path.join(BASE, "data", "fonti", "ns_collectors.xlsx")
DEST = os.path.join(BASE, "data", "fonti", "nscollectors.json")

FOGLIO = "EUR"              # si importano le uscite europee
REGIONE = "EUR"
PIATTAFORMA = "nsw1"        # il file non contiene Switch 2
PRIMA_RIGA_DATI = 5

EPOCA_EXCEL = datetime.date(1899, 12, 30)   # convenzione dei seriali Excel


def da_seriale(valore):
    """Un seriale Excel (giorni dal 1899-12-30) in ISO. 44630 -> 2022-03-10."""
    if valore is None or str(valore).strip() == "":
        return ""
    try:
        return (EPOCA_EXCEL + datetime.timedelta(days=int(float(valore)))).isoformat()
    except (ValueError, TypeError, OverflowError):
        return ""


def scompone_cart_id(cart_id):
    """'LA-H-ALERA-EUR' -> ('ALERA', 'EUR').

    Il codice gioco identifica il titolo, il suffisso l'edizione regionale: e' cosi'
    che si riconoscono le versioni localizzate (lo stesso gioco ha piu' suffissi).
    """
    m = re.match(r"LA-H-([A-Z0-9]{4,6})-(\w+)$", str(cart_id or ""))
    return (m.group(1), m.group(2)) if m else (None, None)


def tirature(testo):
    """'Collectors (800), Limited (1500)' -> [['Collectors', 800], ['Limited', 1500]].

    La tiratura e' il numero di copie stampate: distingue l'edizione da collezione
    da quella normale, e spiega perche' un gioco si trova solo a prezzi alti.
    """
    return [[nome.strip(), int(n.replace(",", ""))]
            for nome, n in re.findall(r"([A-Za-z][A-Za-z ']+?)\s*\(([\d,]+)\)", str(testo or ""))]


def edizione_limitata(testo):
    """Vero se la dicitura nomina un'edizione non standard."""
    return bool(re.search(r"collector|limited|deluxe|steelbook|signature|premium",
                          str(testo or ""), re.I))


def norm_titolo(s):
    """Stessa normalizzazione del resto della pipeline: se diverge, il confronto
    col catalogo fallisce.

    I simboli (TM), (R), (C) vanno tolti PRIMA di NFKD: la normalizzazione
    trasforma U+2122 in 'TM', che poi resterebbe attaccato al titolo
    ('PokemonTM' invece di 'Pokemon').

    Nota: l'apostrofo diventa uno SPAZIO, non sparisce: 'Let's Go' -> 'let s go'.
    E' lo stesso comportamento di ingest.py e di app.js, e va mantenuto identico
    o il confronto fra i due cataloghi fallirebbe.
    """
    s = re.sub(r"[\u2122\u00ae\u00a9]", " ", str(s or ""))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def righe_da_foglio(righe):
    """Righe grezze (dizionari colonna->valore) -> righe normalizzate.
    Scarta cio' che non ha titolo o Cart ID: senza Cart ID non e' un'edizione
    identificabile.

    DUE CODICI IN UNA CELLA. Due celle del foglio (Just Dance 2020, Dragon Quest Builders)
    contengono la stringa `"LA-H-ATPDA-EUR / LA-H-ATPDC-EUR"`: sono due USCTE distinte
    schiacciate in una cella. Una sola riga qui, con il campo a due valori, avvelena TUTTO
    a valle: `scompone_cart_id` non riconosce il codice (regex ancorata a fine stringa),
    quindi `codice_gioco`/`suffisso_regione` restano `null`, l'identita' cade sull'`:ean:`
    (instabile), e il canonico porta un `cart_id` che il validatore di forma respinge.
    Qui si DIVIDONO in due righe, come fa il progetto a monte (Task 1.7 di nswitch-db).
    Non si sceglie quale tenere: le due uscite esistono, e scartarne una perderebbe un dato.
    """
    fuori = []
    for c in righe:
        titolo = (c.get("titolo") or "").strip()
        cart_id = (c.get("cart_id") or "").strip()
        if not titolo or not cart_id:
            continue
        # Una cella con piu' codici separati da " / " diventa una riga per codice. Il primo
        # candidato valido e' il codice del titolo; gli altri sono le sue varianti regionali.
        codici = [p.strip() for p in cart_id.split(" / ") if p.strip()]
        if not codici:
            continue
        ed = c.get("edizione") or ""
        for codice_cella in codici:
            codice, suffisso = scompone_cart_id(codice_cella)
            fuori.append({
                "titolo": titolo,
                "titolo_norm": norm_titolo(titolo),
                "regione": (c.get("regione") or REGIONE).strip(),
                "data_uscita": da_seriale(c.get("data_seriale")),
                "cart_id": codice_cella,
                "codice_gioco": codice,
                "suffisso_regione": suffisso,
                "editore": (c.get("editore") or "").strip(),
                "numero_catalogo": (c.get("lp") or "").strip(),
                "edizione": ed.strip(),
                "edizione_limitata": edizione_limitata(ed),
                "tirature": tirature(ed),
                "piattaforma": PIATTAFORMA,
                "fonte": "nscollectors",
                "data_lettura": time.strftime("%Y-%m-%d"),
            })
    return fuori


class Xlsx:
    """Lettore minimale di xlsx con sola stdlib: sharedStrings + un foglio."""

    def __init__(self, percorso):
        self.z = zipfile.ZipFile(percorso)
        self.ss = self._stringhe_condivise()
        wb = self.z.read("xl/workbook.xml").decode("utf-8", "ignore")
        rels = self.z.read("xl/_rels/workbook.xml.rels").decode("utf-8", "ignore")
        mappa = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
        self.fogli = {}
        for nome, rid in re.findall(r'<sheet[^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
            self.fogli[nome] = "xl/" + mappa.get(rid, "").lstrip("/")

    def _stringhe_condivise(self):
        try:
            xml = self.z.read("xl/sharedStrings.xml").decode("utf-8", "ignore")
        except KeyError:
            return []
        return [html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S)))
                for si in re.findall(r"<si>(.*?)</si>", xml, re.S)]

    def righe(self, nome_foglio, dalla_riga=1):
        xml = self.z.read(self.fogli[nome_foglio]).decode("utf-8", "ignore")
        for r in re.finditer(r'<row[^>]*r="(\d+)"[^>]*>(.*?)</row>', xml, re.S):
            n = int(r.group(1))
            if n < dalla_riga:
                continue
            celle = {}
            for c in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*)>(.*?)</c>', r.group(2), re.S):
                col, attrs, corpo = c.group(1), c.group(2), c.group(3)
                vm = re.search(r"<v>(.*?)</v>", corpo, re.S)
                v = html.unescape(vm.group(1)) if vm else ""
                if 't="s"' in attrs and v.isdigit() and int(v) < len(self.ss):
                    v = self.ss[int(v)]
                elif 't="inlineStr"' in attrs:
                    v = html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", corpo, re.S)))
                celle[col] = v
            yield n, celle


def leggi_foglio_eur(percorso):
    """Estrae il foglio EUR in righe grezze con i nomi delle colonne."""
    x = Xlsx(percorso)
    if FOGLIO not in x.fogli:
        raise SystemExit(f"foglio {FOGLIO!r} assente dal file: presenti {sorted(x.fogli)}")
    fuori = []
    for n, c in x.righe(FOGLIO, dalla_riga=PRIMA_RIGA_DATI):
        fuori.append({
            "titolo": c.get("A", ""),
            "regione": c.get("B", ""),
            "data_seriale": c.get("C", ""),
            "cart_id": c.get("D", ""),
            "editore": c.get("E", ""),
            "lp": c.get("F", ""),
            "edizione": c.get("G", ""),
            "info": c.get("H", ""),
        })
    return fuori


def main():
    if not os.path.exists(SORGENTE):
        raise SystemExit(
            f"{SORGENTE} assente.\n"
            "  E' il file 'Switch Physical Release Summary' di r/NSCollectors: copialo in data/fonti/.\n"
            "  Non e' versionato (7 MB), quindi va scaricato a parte.")
    grezze = leggi_foglio_eur(SORGENTE)
    righe = righe_da_foglio(grezze)
    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    json.dump({"generato": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "fonte": "r/NSCollectors Switch Physical Release Summary, foglio EUR",
               "regione": REGIONE, "piattaforma": PIATTAFORMA, "righe": righe},
              open(DEST, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    limitate = sum(1 for r in righe if r["edizione_limitata"])
    print(f"scritte {len(righe)} righe in {DEST}")
    print(f"  edizioni limitate: {limitate}")
    print(f"  con tiratura dichiarata: {sum(1 for r in righe if r['tirature'])}")
    print(f"  giochi distinti (per codice gioco): {len({r['codice_gioco'] for r in righe})}")
    print(f"  senza codice gioco riconosciuto: {sum(1 for r in righe if not r['codice_gioco'])}")


if __name__ == "__main__":
    main()
