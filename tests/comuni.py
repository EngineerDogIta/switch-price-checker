"""Helper condivisi dai test: lettori, estrattori di blocchi, vocabolario vietato.

PERCHE' ESISTE QUESTO FILE. Prima `_js()` era definito in 9 file, `_corpo()` in 6 e
`_senza_commenti()` in 2: copie dello stesso codice che possono divergere senza che
nessuno se ne accorga. E la lista delle parole vietate era in 3 file, con contenuti
DIVERSI (`fino a` in uno, `n/d` in un altro): non era una regola applicata tre volte,
erano DUE regole diverse che sembravano la stessa. Il prossimo che le "allineava"
avrebbe rotta una delle due — senza sapere quale. Qui ogni regola ha un nome che dice
il suo SCOPE, cosi' la differenza si legge invece di dedurla.

LE DUE REGOLE, dichiarate:

  FRASI_VIETATE_NEL_TESTO  — si applica al testo VISIBILE all'utente: le etichette
      prodotte da `riferimentiPrezzo()`, le stringhe dei template, lo storico.
      Contiene FRASI: «fino a» e' vietata come parte di «non pagare fino a…», e nel
      testo italiano compare solo in quel contesto.

  PAROLE_VIETATE_NEL_SORGENTE — si applica al SORGENTE (app.js, style.css, commenti):
      rivela un vocabolario di giudizio in chi scrive. Solo PAROLE: «fino a» NON c'e',
      perche' in un commento italiano («scritta fino a oggi») e' innocua e faceva
      fallire il test su un lavoro corretto.
"""
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ------------------------------------------------------------------ lettori
def js():
    """Il sorgente di app/app.js. Nove file lo leggevano ognuno a modo suo."""
    return open(os.path.join(BASE, "app", "app.js"), encoding="utf-8").read()


def css():
    return open(os.path.join(BASE, "app", "style.css"), encoding="utf-8").read()


def tpl():
    """`app/template.html`: il SORGENTE della pagina.

    `app/index.html` e' l'ARTEFATTO di build: un test che legge quello verifica un
    output, non cio' che il prossimo cambiera'.
    """
    return open(os.path.join(BASE, "app", "template.html"), encoding="utf-8").read()


def html():
    return open(os.path.join(BASE, "app", "index.html"), encoding="utf-8").read()


# ------------------------------------------------------- estrattori di blocchi
def corpo(src, nome):
    """Il corpo di una funzione, dalla sua riga fino alla `function` successiva.

    Una finestra a lunghezza fissa (`src[i:i + 700]`) si rompe appena il codice cresce:
    il test fallisce perche' non trova piu' la stringa, non perche' il codice e' sbagliato.
    """
    i = src.index("function " + nome)
    m = re.search(r"\nfunction ", src[i + 1:])
    return src[i:i + 1 + m.start()] if m else src[i:]


def blocco(src, marker, istruzioni=1):
    """Da `marker` fino alla fine di N istruzioni (il primo/N-esimo `;`).

    Serve alle COSTANTI e a cio' che segue il marker: il gestore agganciato al pulsante
    appena creato sta nell'istruzione DOPO.
    """
    i = src.index(marker)
    j = i
    for _ in range(istruzioni):
        j = src.find(";", j) + 1
        if j == 0:
            return src[i:]
    return src[i:j]


def costante(src, marker):
    """Una costante multilinea: da `marker` al `;` che chiude l'istruzione."""
    return blocco(src, marker)


def riga(src, marker):
    """Una voce di oggetto: da `marker` alla virgola che chiude la voce."""
    i = src.index(marker)
    j = src.find(",", i)
    return src[i:j + 1] if j > 0 else src[i:]


def testo_vicino(src, marker, delimitatore):
    """Un frammento di template: da `marker` al primo `delimitatore` reale.

    Il confine e' un carattere del codice (`</p>`, `</div>`, un backtick), non un
    numero di caratteri.
    """
    i = src.index(marker)
    j = src.find(delimitatore, i)
    return src[i:j + 1] if j > 0 else src[i:]


def senza_commenti(src):
    """Toglie i commenti JS rispettando le stringhe e i template literal ANNIDATI.

    Un regex sbaglia in due modi opposti: `//[^\\n]*` mangia anche `https://` dentro una
    stringa, e `findall` delle stringhe pesca quelle CITATE dentro i commenti. Qui si
    scorre il sorgente carattere per carattere: dentro una stringa non si cerca l'inizio
    di un commento, dentro un commento non si contano le stringhe.

    TEMPLATE LITERAL ANNIDATI. La versione precedente trattava `` ` `` come una stringa
    qualunque: con un template literal che ne CONTIENE un altro dentro un `${ }` (pattern
    usato dal render, es. `` `${x ? `<b>${y}</b>` : ""}` ``) il conteggio dei backtick si
    sfasava, un commento `` /* … */ `` successivo restava nel risultato e i test che
    contano parole bandite nel CODICE fallivano su un lavoro corretto. Qui si tiene uno
    stack: `tpl` per un template literal, `brace` per un `${ }` che puo' contenerne un
    altro. Il difetto era latente (il file cresce e lo attiva): ora non puo' piu'.
    """
    out = []
    i, n = 0, len(src)
    stack = []
    while i < n:
        dentro_template = stack and stack[-1] == "tpl"
        dentro_interp = stack and stack[-1] == "brace"
        c = src[i]
        # dentro un template literal: l'unica uscita e' un backtick non escapato
        if dentro_template:
            if c == "\\" and i + 1 < n:
                out.append(src[i]); out.append(src[i + 1]); i += 2; continue
            if c == "`":
                out.append(c); stack.pop(); i += 1; continue
            if c == "$" and i + 1 < n and src[i + 1] == "{":
                out.append("${"); stack.append("brace"); i += 2; continue
            out.append(c); i += 1; continue
        # dentro un commento non si cercano stringhe; l'interpolazione annidata segue
        if dentro_interp:
            if c == "{":
                out.append(c); stack.append("brace"); i += 1; continue
            if c == "}":
                out.append(c); stack.pop(); i += 1; continue
            if c == "`":
                out.append(c); stack.append("tpl"); i += 1; continue
            if c in "\"'":
                q = c; out.append(c); i += 1
                while i < n:
                    if src[i] == "\\" and i + 1 < n:
                        out.append(src[i]); out.append(src[i + 1]); i += 2; continue
                    out.append(src[i]); i += 1
                    if out[-1] == q:
                        break
                continue
            if c == "/" and i + 1 < n and src[i + 1] == "/":
                j = src.find("\n", i); i = n if j < 0 else j; continue
            if c == "/" and i + 1 < n and src[i + 1] == "*":
                j = src.find("*/", i + 2); i = n if j < 0 else j + 2; continue
            out.append(c); i += 1; continue
        # livello esterno
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in "\"'":
            q = c
            out.append(c)
            i += 1
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    out.append(src[i]); out.append(src[i + 1]); i += 2
                    continue
                out.append(src[i])
                i += 1
                if out[-1] == q:
                    break
            continue
        if c == "`":
            out.append(c); stack.append("tpl"); i += 1; continue
        out.append(c)
        i += 1
    return "".join(out)


# ------------------------------------------------------------- il vocabolario
# Si applica al testo VISIBILE. Contiene FRASI: «fino a» vale come parte di
# «non pagare fino a…».
FRASI_VIETATE_NEL_TESTO = (
    "non pagare", "non spendere", "conviene", "affare", "attenzione", "meglio",
    "evita", "sovrapprezzato", "fino a", "non sappiamo", "sei in linea",
    "buon prezzo", "ottimo", "consiglio", "n/d",
)

# Si applica al SORGENTE, commenti inclusi. Solo PAROLE: «fino a» e «n/d» NON ci sono,
# perche' in un commento italiano sono innocui e facevano fallire il test su un lavoro
# corretto (misurato: «scritta fino a oggi» nel commento sullo storico v1).
PAROLE_VIETATE_NEL_SORGENTE = (
    "non pagare", "non spendere", "conviene", "affare", "attenzione", "meglio",
    "evita", "sovrapprezzato", "non sappiamo", "sei in linea", "buon prezzo",
    "ottimo", "consiglio",
)


def blocco_media(src, min_width):
    """Il CONTENUTO di `@media (min-width: Npx) { ... }`, o None se non c'e'.

    Bilancia le graffe invece di tagliare a lunghezza fissa: dentro una media query ci
    sono regole annidate, e un taglio a N caratteri si romperebbe appena si aggiunge
    una regola.

    I COMMENTI vengono tolti prima di contare: una graffa in un commento (`esempio {`)
    farebbe sfasare il conteggio e la funzione restituirebbe None — cioe' il test
    direbbe «manca la media query» mentre la media query c'e'. MISURATO: un `{` in un
    commento faceva fallire 3 test su un CSS corretto.
    """
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    m = re.search(rf"@media\s*\(min-width:\s*{min_width}px\)\s*\{{", src)
    if not m:
        return None
    i = m.end() - 1
    livello = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            livello += 1
        elif src[j] == "}":
            livello -= 1
            if livello == 0:
                return src[i + 1:j]
    return None


def fuori_dai_media(src):
    """Il CSS che NON sta dentro nessuna media query.

    Serve a verificare che una regola valga solo da desktop: se `#vista` diventa una
    griglia anche fuori dalle media query, il layout mobile e' cambiato — ed e' il
    difetto da impedire.
    """
    out, i = [], 0
    while i < len(src):
        m = re.search(r"@media[^{]*\{", src[i:])
        if not m:
            out.append(src[i:])
            break
        inizio = i + m.start()
        out.append(src[i:inizio])
        livello, j = 0, inizio + len(m.group(0)) - 1
        while j < len(src):
            if src[j] == "{":
                livello += 1
            elif src[j] == "}":
                livello -= 1
                if livello == 0:
                    break
            j += 1
        i = j + 1
    return "".join(out)

def dichiarazione_di(src, selettore_id, proprieta):
    """Il valore di `proprieta` per `selettore_id`, cercato in QUALUNQUE selettore.

    Serve a non dipendere dall'ORDINE dei selettori raggruppati: in
    `#a, #b, #lista { grid-column: 1 }` il selettore di `#lista` e' in MEZZO alla lista,
    e un regex che cerca l'id attaccato alla graffa non lo trova — il test direbbe «#lista
    non ha una cella» mentre ce l'ha. MISURATO: riordinare i selettori dello stesso blocco
    (operazione legittima e senza effetti sul layout) faceva fallire il test.

    Cerca ogni blocco `selettore { corpo }` e, se il selettore CONTIENE `selettore_id`,
    restituisce il valore della proprieta' richiesta. None se non c'e'.
    """
    for m in re.finditer(r"([^{}]+)\{([^}]*)\}", src):
        if selettore_id in m.group(1):
            prop = re.search(rf"{proprieta}\s*:\s*([^;]+)", m.group(2))
            if prop:
                return prop.group(1).strip()
    return None
