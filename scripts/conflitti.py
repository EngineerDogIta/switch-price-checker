"""Elenca i conflitti di identita'. Diagnostica: NON modifica nulla.

Usage: python3 scripts/conflitti.py [--db PATH]
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import apri, DB


def main(percorso=DB):
    c = apri(percorso)
    print(f"DB: {percorso}")

    print("\n1) uid provvisori (nessun codice, nessun EAN):")
    q_tmp = "SELECT count(*) FROM gioco WHERE uid LIKE '%:tmp:%'"
    for r in c.execute("SELECT uid,titolo,piattaforma FROM gioco WHERE uid LIKE '%:tmp:%'"
                       " ORDER BY titolo LIMIT 20"):
        print(f"   {r['uid']:20} {r['titolo'][:60]}")
    print(f"   totale: {c.execute(q_tmp).fetchone()[0]}")

    print("\n2) STESSO codice Nintendo, stessa piattaforma, DATE di uscita diverse:")
    print("   (legittimo: il codice identifica il gioco, la data distingue l'uscita — vedi D8)")
    for r in c.execute("""SELECT codice_nintendo, count(*) n, group_concat(uid,' | ') u,
                                 group_concat(titolo,' | ') t
                          FROM gioco WHERE codice_nintendo IS NOT NULL
                          GROUP BY piattaforma, codice_nintendo HAVING n>1 ORDER BY n DESC"""):
        print(f"   {r['codice_nintendo']}: {r['n']} uscite -> {r['u']}")

    print("\n2b) STESSO codice + STESSA data (questo si' sarebbe una fusione da esaminare):")
    q_2b = """SELECT count(*) FROM (SELECT piattaforma,codice_nintendo,data_uscita,count(*) n
                     FROM gioco WHERE codice_nintendo IS NOT NULL
                     GROUP BY piattaforma,codice_nintendo,data_uscita HAVING n>1)"""
    n = c.execute(q_2b).fetchone()[0]
    print(f"   {n}  (atteso: 0)")

    print("\n3) titoli identici su piattaforme diverse (fatti duplicati?):")
    for r in c.execute("SELECT titolo_norm, count(*) n FROM gioco GROUP BY titolo_norm HAVING n>1 LIMIT 10"):
        print(f"   {r['titolo_norm'][:50]}: {r['n']}")

    print("\n4) cart_id nel dominio sbagliato (dovrebbe essere 0 dopo l'import):")
    q_4 = "SELECT count(*) FROM gioco WHERE cart_id IS NOT NULL AND cart_id NOT GLOB 'LA-H-*-*'"
    print(f"   {c.execute(q_4).fetchone()[0]}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()
    sys.exit(main(a.db))
