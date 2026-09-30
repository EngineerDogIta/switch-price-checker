"""Normalizzazione di titoli, piattaforme, codici. Solo stdlib."""
import re
import unicodedata
SUFFISSI_PIATTAFORMA = [
    (r"\bNSW2\b|\bSWITCH\s*2\b|\bNINTENDO\s*SWITCH\s*2\b", "nsw2"),
    (r"\bNSW\b|\bSWITCH\b(?!\s*2)|\bNINTENDO\s*SWITCH\b(?!\s*2)", "nsw1"),
]
# MAI "Deluxe"/"Ultimate"/"Collector": sono edizioni diverse = prodotti diversi (P3).
_RUMORE = re.compile(r"(\bNSW2\b|\bNSW\b|\bNintendo\s+Switch\s*2\b|\bNintendo\s+Switch\b|"
                     r"\bSwitch\s*2\b|\bSwitch\b|\bPS[45]\b|\bXBSX\b|\bPS3\b|"
                     r"\(LATAM\)|\bLATAM\b|™|®|©)", re.I)
_EDIZIONE = re.compile(r"\b(Deluxe|Ultimate|Collector'?s?|Limited|Special|Premium|Gold|Complete)\b", re.I)
# ™ ® © vanno tolti PRIMA di NFKD: NFKD trasforma ™ in "TM" e il titolo diventerebbe
# "pokemontm" invece di "pokemon". Verificato con test_accento_e_punteggiatura_non_contano.
_MARCHI = re.compile(r"[™®©]")


def _ascii(txt):
    t = unicodedata.normalize("NFKD", str(txt))
    return "".join(c for c in t if not unicodedata.combining(c))


def _slug(txt):
    """Chiave di confronto titoli: toglie marchi, piattaforma e punteggiatura."""
    txt = _MARCHI.sub(" ", str(txt))
    txt = _ascii(txt)
    txt = _RUMORE.sub(" ", txt)
    txt = re.sub(r"[^0-9a-zA-Z]+", " ", txt).strip().lower()
    return re.sub(r"\s+", " ", txt)


def _slug_semplice(txt):
    """Slug SENZA rimozione del rumore: serve alle SENTINELLE, che devono restare leggibili.
    Con _slug un 'PS5' verrebbe cancellato dal pattern dei rumori e la sentinella
    diventerebbe 'non-mappato-' (vuota). Verificato con test_ignoto_non_e_indovinato."""
    t = re.sub(r"[^0-9a-zA-Z]+", "-", _ascii(txt))
    return re.sub(r"-+", "-", t).strip("-").lower()


def normalizza_titolo(titolo):
    """Chiave di confronto fra fonti. Non solleva mai: input vuoto -> ''."""
    if not titolo:
        return ""
    return _slug(str(titolo))


def normalizza_piattaforma(raw):
    """'NSW' -> 'nsw1'. Un ignoto resta visibile come 'non-mappato-<slug>' (mai indovinare)."""
    if not raw:
        return "non-mappato-"
    for pattern, canonico in SUFFISSI_PIATTAFORMA:
        if re.search(pattern, raw, re.I):
            return canonico
    return "non-mappato-" + _slug_semplice(raw)


def checksum_ean13(dodici):
    """Cifra di controllo per le prime 12 cifre (pesi 1,3 alternati)."""
    if len(dodici) != 12 or not dodici.isdigit():
        raise ValueError("servono 12 cifre")
    tot = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(dodici))
    return (10 - tot % 10) % 10
def ean13_valido(codice):
    """True solo per un EAN-13 di 13 cifre con cifra di controllo corretta."""
    if not codice or not isinstance(codice, str):
        return False
    codice = codice.strip()
    if len(codice) != 13 or not codice.isdigit():
        return False
    return checksum_ean13(codice[:12]) == int(codice[12])
def a_ean13(codice):
    """UPC-12 -> EAN-13 (padding '0') se il checksum torna; None se non convertibile/invalido."""
    if not codice or not isinstance(codice, str):
        return None
    c = re.sub(r"\D", "", codice.strip())
    c13 = "0" + c if len(c) == 12 else (c if len(c) == 13 else None)
    if c13 is None:
        return None
    return c13 if ean13_valido(c13) else None
FORMATI_CODICE = ("ean_13", "ean_8", "upc_a", "upc_e", "qr_code")
def normalizza_scansione(grezzo, formato):
    """Riduce una lettura del decoder a {"ean", "formato", "testo", "motivo"}.
    upc_a == ean_13 con lo '0' davanti: si normalizza. ean_8 e upc_e NON sono giochi:
    restano dichiarati e senza ean. Un QR contiene TESTO: si prova a estrarne un EAN.
    """
    g = (grezzo or "").strip() if isinstance(grezzo, str) else ""
    f = (formato or "").lower()
    out = {"ean": None, "formato": f, "testo": "", "motivo": ""}
    if not g:
        out["motivo"] = "lettura vuota"
        return out
    if f in ("ean_13", "upc_a"):
        e = a_ean13(g)
        out["ean"] = e
        if not e:
            out["motivo"] = f"codice {f} con cifra di controllo non valida"
            out["testo"] = g
        return out
    if f == "ean_8":
        out["testo"] = g
        out["motivo"] = "EAN-8: formato per imballaggi piccoli, non per giochi"
        return out
    if f == "upc_e":
        out["testo"] = g
        out["motivo"] = "UPC-E: formato compresso, non espandibile senza ambiguita'. Digita il codice a 12 o 13 cifre"
        return out
    if f == "qr_code":
        out["testo"] = g
        cifre = re.sub(r"\D", "", g)
        e = a_ean13(cifre) if cifre else None
        if e:
            out["ean"] = e
            out["formato"] = "qr_contiene_ean"
        else:
            out["formato"] = "qr_testo"
            out["motivo"] = "QR con testo, non un codice prodotto: si cerca per titolo"
        return out
    out["testo"] = g
    out["motivo"] = f"formato {f} non gestito"
    return out
