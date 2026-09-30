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
