"""DB -> data/catalogo.json. Riproduce il contratto che app.js legge (vedi piano §5).
Nessun derivato e' salvato: ancora* si ricalcola qui, in un solo punto."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, DB
from prezzo import media_listini_fisici
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(BASE, "data", "catalogo.json")

def etichetta(tipo, n, fonte):
    if tipo == "listino_fisico":   return "listino cartuccia"
    if tipo == "listino_digitale": return "listino eShop (edizione digitale)"
    if tipo == "minimo_negozio_oggi":
        k = n or 1
        return f"minimo in negozio oggi ({k} offert{'a' if k == 1 else 'e'})"
    if tipo == "usato_negozio":    return "Vendita usato"
    if tipo == "acquisto_contanti":return "Acquisto contanti"
    if tipo == "permuta":          return "Permuta"
    if tipo == "usato_mediano":
        return f"usato mediano su {n} annunci Vinted"
    return tipo.replace("_", " ")          # tipo nuovo: non rompe la resa
