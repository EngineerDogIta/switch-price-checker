"""Trasforma una Issue Form compilata in un overlay data/modifiche/<slug>.json.

E' il primo anello del «template per elemento»: una persona compila la scheda di UN gioco
dal browser (`.github/ISSUE_TEMPLATE/correzione-gioco.yml`), e questo script converte il
corpo dell'issue nel file di testo che la CI sa validare e applicare. Nessuno deve
conoscere git, il JSON o il database.

Il corpo di una Issue Form e' markdown con un'intestazione `### <campo>` per ogni campo.
Si legge quello (non un formato inventato), si normalizzano i valori e si costruisce
l'overlay con la stessa forma dei file scritti a mano. La validazione di merito resta a
`verifica_modifica.py`: qui si traduce, e ci si ferma se la traduzione non e' valida.

Usage:
    da_issue.py --body-file /tmp/issue.md --issue 123 --out-dir data/modifiche
    da_issue.py --body-file - --issue 123           # JSON sulla stdout, senza scrivere
"""
import argparse, datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifica_modifica import (verifica_overlay, slug_file, TIPI_OSSERVAZIONE,
                               FONTE_PREZZO_DEFAULT, FONTE_DATI_DEFAULT)

# Le intestazioni della Issue Form, nell'ordine in cui compaiono. La chiave e' il nome
# logico del campo; il valore e' l'etichetta esatta scritta nel modulo.
CAMPI = {
    "uid": "UID del gioco",
    "tipo": "Tipo di correzione",
    "valore": "Valore",
    "comparabili": "Comparabili (solo per usato mediano)",
    "editore": "Editore",
    "data_uscita": "Data di uscita (AAAA-MM-GG)",
    "cart_id": "Cart ID (LA-H-...)",
    "edizione": "Edizione",
    "ean13": "Codice a barre (EAN-13)",
    "origine": "Origine del dato",
    "data_lettura": "Data della lettura (AAAA-MM-GG)",
    "motivo": "Motivo",
}

TIPO_DATI = "dati di catalogo"
TIPO_BARCODE = "codice a barre"
TIPO_RIMUOVI = "rimuovi gioco"

# I campi del modulo che finiscono in `modifiche.gioco`.
CAMPI_GIOCO = {"editore": "editore", "data_uscita": "data_uscita",
               "cart_id": "cart_id", "edizione": "edizione"}


def parse_body(testo):
    """Markdown di Issue Form -> {etichetta: valore}. Salta i placeholder vuoti.

    Le forme di GitHub rendono ogni campo come `### <etichetta>` seguito dal valore; un
    campo non compilato vale `_No response_`. Le risposte possono essere su piu' righe.
    """
    out, corrente, buf = {}, None, []
    for riga in (testo or "").splitlines():
        if riga.startswith("### "):
            if corrente is not None:
                out[corrente] = "\n".join(buf).strip()
            corrente, buf = riga[4:].strip(), []
        elif corrente is not None:
            buf.append(riga)
    if corrente is not None:
        out[corrente] = "\n".join(buf).strip()
    # Il valore vuoto di GitHub, piu' le varianti che un utente puo' digitare a mano.
    vuoti = {"_no response_", "no response", "_nessuna risposta_", "-", ""}
    return {k: ("" if v.strip().lower() in vuoti else v.strip()) for k, v in out.items()}


def risposte_logiche(body):
    """Mappa le etichette della forma sui nomi logici dei campi."""
    grezze = parse_body(body)
    inverse = {etichetta: nome for nome, etichetta in CAMPI.items()}
    out = {}
    for etichetta, valore in grezze.items():
        nome = inverse.get(etichetta)
        if nome:
            out[nome] = valore
    return out


def _numero(testo):
    """'29,99' -> 29.99. None se non e' un numero. Virgola e spazio come separatore."""
    if testo is None or testo == "":
        return None
    s = str(testo).strip().replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _intero(testo):
    n = _numero(testo)
    return int(n) if n is not None else None


def overlay_da(risposte, issue=None, oggi=None):
    """Costruisce l'overlay dalle risposte logiche. Non valida: lo fa verifica_overlay."""
    uid = (risposte.get("uid") or "").strip()
    tipo = (risposte.get("tipo") or "").strip().lower()
    motivo = (risposte.get("motivo") or "").strip()
    oggi = oggi or datetime.date.today().isoformat()
    data_lettura = (risposte.get("data_lettura") or "").strip() or oggi
    # La FONTE di una correzione e' sempre una fonte manuale del database: il testo di
    # `origine` finisce nel motivo, non nel campo `fonte` (che deve esistere in tabella).
    origine = (risposte.get("origine") or "").strip()
    if origine and origine not in motivo:
        motivo = (motivo + f" — origine: {origine}").strip(" —")

    mod = {"gioco": {}, "osservazioni": [], "barcode": [], "rimuovi_barcode": []}

    if tipo in TIPI_OSSERVAZIONE:
        o = {"tipo": tipo, "valore": _numero(risposte.get("valore")),
             "fonte": FONTE_PREZZO_DEFAULT, "data_lettura": data_lettura}
        if tipo == "usato_mediano":
            o["n"] = _intero(risposte.get("comparabili"))
        mod["osservazioni"].append(o)

    # `dati di catalogo` esplicito, oppure i campi compilati anche con un altro tipo.
    # Se non ne compila nessuno, verifica_overlay segnala «nessuna modifica concreta».
    for sorgente, colonna in CAMPI_GIOCO.items():
        v = (risposte.get(sorgente) or "").strip()
        if v:
            mod["gioco"][colonna] = v

    ean = (risposte.get("ean13") or "").strip()
    if ean or tipo == TIPO_BARCODE:
        mod["barcode"].append({"ean13": ean, "fonte": FONTE_DATI_DEFAULT})

    if tipo == TIPO_RIMUOVI:
        mod["rimuovi"] = True

    overlay = {"uid": uid, "motivo": motivo, "modifiche": mod}
    if issue is not None:
        overlay["issue"] = int(issue)
    return overlay


def main(argv=None):
    ap = argparse.ArgumentParser(description="Issue Form -> overlay data/modifiche/*.json")
    ap.add_argument("--body-file", required=True,
                    help="file con il corpo dell'issue ('-' per stdin)")
    ap.add_argument("--issue", help="numero dell'issue, per tracciabilita'")
    ap.add_argument("--out-dir", help="scrive qui <slug>.json (default: stdout)")
    a = ap.parse_args(argv)
    if a.body_file == "-":
        testo = sys.stdin.read()
    else:
        with open(a.body_file, encoding="utf-8") as f:
            testo = f.read()
    overlay = overlay_da(risposte_logiche(testo), issue=a.issue)
    problemi = verifica_overlay(overlay)
    if problemi:
        print("IMPOSSIBILE GENERARE L'OVERLAY", file=sys.stderr)
        for m in problemi:
            print(f"  - {m}", file=sys.stderr)
        return 1
    testo_json = json.dumps(overlay, ensure_ascii=False, indent=2) + "\n"
    if a.out_dir:
        os.makedirs(a.out_dir, exist_ok=True)
        # Il nome deriva dall'uid e non contiene ':' (invalido su Windows): vedi slug_file.
        percorso = os.path.join(a.out_dir, slug_file(overlay["uid"]) + ".json")
        with open(percorso, "w", encoding="utf-8") as f:
            f.write(testo_json)
        print(percorso)
    else:
        sys.stdout.write(testo_json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
