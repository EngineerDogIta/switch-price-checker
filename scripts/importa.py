"""Importa i JSON raccolti nel DB. Ogni fase e' tracciata in import_fase e ripartibile."""
import hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, DB
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATI = os.path.join(BASE, "data")

FONTI = [
    ("deku_deals",          "eShop Nintendo", "listino",     "https://www.nintendo.it/",  None),
    ("cex_it",              "CeX Italia",     "statistica",  "https://it.webuy.com/",     None),
    ("vinted_switch_deals", "Vinted",         "statistica",  "https://www.vinted.it/",    None),
    ("nscollectors",        "r/NSCollectors", "censimento",  None,                        None),
    ("cataloghi",           "Cataloghi",      "catalogo",    None,                        None),
]


def iso_data(v):
    """gg/mm/aaaa -> aaaa-mm-gg; ISO resta; anno nudo resta; TBD/vuoto/ignoto -> None."""
    s = (v or "").strip()
    if not s: return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s): return s
    if re.fullmatch(r"\d{4}", s): return s
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        g, me, a = m.groups()
        return f"{a}-{int(me):02d}-{int(g):02d}"
    return None


def ean13_ok(codice):
    return bool(re.fullmatch(r"\d{13}", codice or ""))
