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


def uid_da(piattaforma, codici, eans, titolo_norm, disambigua=None):
    """Identita' STABILE dell'USCITA. Vedi D1 e D8.

    `codici` e' una lista ordinata di candidati, dal piu' affidabile: il codice da
    `codice_gioco`, poi quello ricavato dal `cart_id`. Il primo valido vince.
    L'ultima spiaggia e' `tmp:<titolo_norm>`: NON un segnaposto fisso, o 398 righe
    collassano in un gioco solo (misurato: da 2911 giochi a 2513).
    """
    for cod in codici or []:
        cod = (cod or "").strip().upper()
        if re.fullmatch(r"[A-Z0-9]{4,6}", cod):
            return f"{piattaforma}:{cod}:{disambigua}" if disambigua else f"{piattaforma}:{cod}"
    for e in eans or []:
        if ean13_ok(e):
            return f"{piattaforma}:ean:{e}"
    return f"{piattaforma}:tmp:{titolo_norm}"


def codice_da_cart_id(cart_id):
    """'LA-H-AABQA-EUR' -> 'AABQA'. None se il campo non e' un codice (45 righe hanno un editore)."""
    m = re.fullmatch(r"LA-H-([A-Z0-9]{4,6})-[A-Z0-9]+", (cart_id or "").strip())
    return m.group(1) if m else None


def chiave_da_uid(uid):
    """Per la colonna identita_chiave. Distingue una chiave forte da un titolo di ripiego."""
    coda = uid.split(":", 1)[1]
    if coda.startswith("tmp:"): return "provvisoria"
    if coda.startswith("ean:"): return "ean"
    return "codice+data" if coda.count(":") >= 1 else "codice"
