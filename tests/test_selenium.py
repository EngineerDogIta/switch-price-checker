"""Test sui percorsi d'uso REALI, guidati da un browser (Selenium).

PERCHE' QUESTI TEST ESISTONO, e cosa aggiungono agli altri.
`test_ui.py` e `test_layout.py` leggono il sorgente: dicono che un `id` c'e' e che
una regola CSS e' scritta, non che il browser la applica. I due probe CDP misurano il
DOM vivo ma coprono UN caso per file. Questi test guidano l'app come farebbe una
persona: aprono `index.html` da `file://`, digitano nel campo VERO, premono Invio,
cliccano, e leggono il DOM calcolato (stili, rettangoli, attributi). Sono i test che
si accorgono di un `getElementById` che restituisce null, di una riga marcata che
resta accesa dopo la chiusura, di una griglia desktop che ingoia la colonna sinistra
— difetti che il sorgente puo' avere tutti corretti e il browser no.

La divisione Design (UX Architect, UI Designer, Accessibility Auditor) ha indicato
cosa sorvegliare: i tre racconti della stessa cartuccia (scheda / riga marcata /
storico), il segno dell'edizione che distingue, la cifra vuota, i bersagli tattili e
l'ordine di tabulazione. Ogni test cita in docstring il difetto storico che protegge.

Sono OPZIONALI come i probe: senza Selenium o senza un browser si saltano, e la suite
normale (`python3 -m unittest discover -s tests -t .`) resta verde. Per eseguirli:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m unittest tests.test_selenium -v
"""
import os
import re
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selenium_comuni
from selenium_comuni import CasoBrowser, Keys, WebDriverWait, EC, By
from comuni import FRASI_VIETATE_NEL_TESTO


def setUpModule():
    selenium_comuni.setUpModule()


def tearDownModule():
    selenium_comuni.tearDownModule()


# ============================================================ apertura e ricerca
class TestRicerca(CasoBrowser):
    def test_apertura_rende_lista_con_titolo_e_cifra(self):
        """Il primo gesto, in negozio: cercare un titolo. Protegge il campo che
        esisteva ma era largo ~20 caratteri (style.css:42-44) e le righe senza
        numero (test_ui.py:265-270)."""
        self.viewport(1200, 900)
        self.cerca("mario")
        self.assertGreater(self.n_righe(), 0, "la ricerca non rende alcuna riga")
        prima = self.righe()[0]
        self.assertTrue(prima.find_element(By.CSS_SELECTOR, ".riga-titolo").text.strip(),
                        "la riga non ha un titolo visibile")
        self.assertEqual(len(prima.find_elements(By.CSS_SELECTOR, ".cifra")), 1,
                         "ogni riga mostra una sola cifra (listino o vuoto)")
        self.assertTrue(self.el("#risultato .vuoto").is_displayed(),
                        "a freddo il dettaglio deve spiegare cosa ci comparira'")

    def test_ricerca_sotto_due_caratteri_svuota_lista_e_conteggio(self):
        """Digitando in fretta fino a un carattere: la lista si svuota e il
        contatore non deve restare a leggere «60 di 607» sopra il nulla
        (app.js:590-597). Il commento nel codice dice «resta quella di prima»:
        il test inchioda cio' che il codice fa DAVVERO."""
        self.viewport(390, 844)
        self.cerca("mario")
        self.assertGreater(self.n_righe(), 0)
        self.cerca("m")
        self.assertEqual(self.n_righe(), 0, "sotto i 2 caratteri la lista va svuotata")
        self.assertEqual(self.conteggio("#lista .nessun-risultato"), 0,
                         "una query corta non e' «nessun risultato»")
        self.assertEqual(self.el("#conteggio").text.strip(), "",
                         "il contatore non deve sopravvivere a una lista svuotata")

    def test_zero_risultati_dichiara_il_vuoto(self):
        """Un refuso non deve somigliare a un'app guasta: si dice che non c'e' nulla
        e si offre il passo successivo (app.js:608-614)."""
        for w, h in ((1200, 900), (390, 844)):
            with self.subTest(larghezza=w):
                self.viewport(w, h)
                self.cerca("zzzqqq")
                self.assertEqual(self.n_righe(), 0)
                self.assertEqual(self.conteggio("#lista .nessun-risultato"), 1)
                self.assertIn("Nessun gioco trovato", self.leggi("#lista .nessun-risultato"))
                self.assertEqual(self.el("#conteggio").text.strip(), "")

    def test_troncamento_dichiarato_in_cima_alla_lista(self):
        """Il tetto di 60 righe non deve essere silenzioso: «60 di N» sta SOPRA la
        lista, non a fondo pagina (dove era a 4076px, app.js:695-698)."""
        self.viewport(1200, 900)
        self.cerca("world")
        self.assertEqual(self.n_righe(), 60)
        c = self.el("#conteggio")
        self.assertRegex(c.text.strip(), r"^60 di \d+$")
        self.assertGreater(int(c.text.strip().split("di")[1]), 60)
        self.assertEqual(self.ev("return document.getElementById('conteggio').nextElementSibling.id"),
                         "lista", "il contatore deve precedere la lista")

    def test_data_dello_storico_in_formato_italiano(self):
        """La voce dello storico nasce ISO per ordinarsi, ma a schermo e' la terza
        data in un formato diverso: passa da dataBreve (app.js:742)."""
        self.viewport(390, 844)
        self.cerca("mario")
        self.apri_riga(0)
        if not self.con_memoria():
            self.skipTest("storico non disponibile: localStorage vietato su file://")
        meta = self.leggi("#storico .meta")
        self.assertIsNotNone(meta)
        self.assertRegex(meta, r"\d{2}/\d{2}/\d{4}")
        self.assertNotRegex(meta, r"\d{4}-\d{2}-\d{2}", "la data ISO non deve comparire")

    def test_nessun_giudizio_nel_testo_visibile(self):
        """Il vocabolario del progetto vale sulla superficie piu' grande, la scheda:
        si legge cio' che il browser RENDE, non il sorgente."""
        self.viewport(1200, 900)
        self.cerca("mario")
        self.apri_riga(0)
        testo = " ".join(self.driver.find_element(By.TAG_NAME, "body").text.lower().split())
        trovate = [f for f in FRASI_VIETATE_NEL_TESTO if f in testo]
        self.assertEqual(trovate, [], f"tono prescrittivo a schermo: {trovate}")


# ============================================================ la scheda e il segno
class TestScheda(CasoBrowser):
    def test_apertura_allinea_titolo_segno_e_una_sola_riga(self):
        """La scheda, la riga marcata e lo storico raccontano la STESSA cartuccia.
        Sul desktop la lista sta accanto al dettaglio: senza un segno non si sa piu'
        quale gioco si guarda (probe_desktop.js:70, app.js:46-54)."""
        self.viewport(1200, 900)
        self.cerca("mario")
        bottone = self.righe()[0]
        titolo_riga = bottone.find_element(By.CSS_SELECTOR, ".riga-titolo").text.strip()
        data_i = bottone.get_attribute("data-i")
        bottone.click()
        self.ferma(0.3)
        self.assertTrue(self.scheda_aperta(), "il clic non apre la scheda")
        self.assertEqual(self.pulito(self.leggi("#risultato .intestazione h2")), self.pulito(titolo_riga))
        marcate = self.marcate()
        self.assertEqual(len(marcate), 1, "deve esserci ESATTAMENTE una riga marcata")
        self.assertEqual(marcate[0].get_attribute("data-i"), data_i,
                         "la riga marcata non e' quella cliccata")

    def test_bordo_riga_aperta_e_il_token_azione(self):
        """Il segno della riga scelta e' un BORDO (non un riempimento, che si legge
        come pulsante premuto) e usa il token d'azione (style.css:79)."""
        self.viewport(1200, 900)
        self.cerca("ab")
        self.apri_riga(0)
        marcata = self.marcate()[0]
        colore = self.driver.execute_script(
            "return getComputedStyle(arguments[0]).borderTopColor", marcata)
        self.assertEqual(colore, "rgb(179, 0, 13)", "il bordo non usa --azione (#b3000d)")
        altre = [b for b in self.righe() if b.get_attribute("aria-current") != "true"]
        self.assertTrue(altre)
        altro_colore = self.driver.execute_script(
            "return getComputedStyle(arguments[0]).borderTopColor", altre[0])
        self.assertNotEqual(altro_colore, colore, "anche le righe non scelte sono rosse")

    def test_chiudi_scheda_ripristina_lista_e_spegne_il_segno(self):
        """Sul telefono la scheda arriva a ~975px su 844: senza il pulsante i
        risultati restano irraggiungibili. Chiudendo, il segno DEVE spegnersi
        (app.js:335-347)."""
        self.viewport(390, 844)
        self.cerca("minecraft")
        self.apri_riga(0)
        self.assertTrue(self.scheda_aperta())
        self.el("#chiudi-scheda").click()
        self.ferma(0.3)
        self.assertEqual(self.ev("return document.getElementById('risultato').childElementCount"), 0,
                         "chiudere deve svuotare la scheda")
        self.assertEqual(len(self.marcate()), 0, "nessuna riga marcata per una scheda chiusa")
        self.assertGreater(self.n_righe(), 0, "i risultati devono tornare visibili")
        self.assertEqual(self.ev("return document.activeElement.id"), "q",
                         "il fuoco torna al campo di ricerca")

    def test_nuova_ricerca_che_esclude_il_gioco_chiude_la_scheda(self):
        """CASO B del probe: cercando un altro titolo, la scheda del gioco precedente
        non deve restare in alto senza un segno che la spieghi (app.js:600-605)."""
        self.viewport(1200, 900)
        self.cerca("mario")
        self.apri_riga(0)
        self.cerca("zelda")
        self.assertEqual(self.ev("return document.getElementById('risultato').childElementCount"), 0,
                         "la scheda vecchia e' rimasta aperta")
        self.assertEqual(len(self.marcate()), 0)
        self.assertGreater(self.n_righe(), 0)

    def test_storico_riapre_allineando_lista_e_segno(self):
        """CASO A del probe: riaprire una voce di storico di un gioco diverso da
        quelli in lista deve portare la lista su quel gioco e marcare QUELLA riga,
        non lasciare il segno altrove (app.js:317-333, 746-753)."""
        self.viewport(1200, 900)
        self.cerca("mario")
        self.apri_riga(0)
        titolo_storico = self.leggi("#risultato .intestazione h2").strip()
        self.cerca("zelda")
        self.apri_riga(0)
        if not self.con_memoria():
            self.skipTest("storico non disponibile: localStorage vietato su file://")
        voci = [b for b in self.els("#storico ul button") if titolo_storico[:12].lower() in b.text.lower()]
        self.assertTrue(voci, "la voce di storico del primo gioco non c'e'")
        voci[0].click()
        self.ferma(0.3)
        self.assertIn(titolo_storico[:12].lower(),
                      self.driver.find_element(By.ID, "q").get_attribute("value").lower(),
                      "il campo non si e' allineato al gioco riaperto")
        self.assertIn(titolo_storico[:12].lower(),
                      self.leggi("#risultato .intestazione h2").lower())
        marcate = self.marcate()
        self.assertEqual(len(marcate), 1)
        self.assertIn(titolo_storico[:12].lower(),
                      marcate[0].find_element(By.CSS_SELECTOR, ".riga-titolo").text.lower(),
                      "la riga marcata non e' quella della scheda riaperta")


# ============================================================ il disegno
class TestDisegno(CasoBrowser):
    def test_desktop_due_colonne_colonna_sinistra_piena(self):
        """A 1200px lista a sinistra, dettaglio a destra. Il difetto storico: la
        scheda alta gonfiava la riga 1 della griglia e la lista finiva a 918px,
        sotto una colonna sinistra VUOTA (style.css:333-343, probe_desktop.js:72-78)."""
        self.viewport(1200, 900)
        self.cerca("mario")
        self.apri_riga(0)
        self.assertEqual(self.ev("return getComputedStyle(document.getElementById('vista')).display"),
                         "grid")
        self.assertEqual(self.ev("return getComputedStyle(document.querySelector('main')).maxWidth"),
                         "1180px")
        r = self.ev("""
          var q = (s) => { var b = document.querySelector(s).getBoundingClientRect();
                           return {left:b.left,right:b.right,top:b.top,bottom:b.bottom}; };
          return { lista:q('#lista'), dett:q('#risultato'), cerca:q('#cerca') };
        """)
        self.assertLessEqual(r["lista"]["right"], r["dett"]["left"] + 1,
                             "la lista non e' a sinistra del dettaglio")
        self.assertLess(abs(r["dett"]["top"] - r["cerca"]["top"]), 24,
                        "il dettaglio non e' allineato in alto col campo")
        self.assertLessEqual(r["lista"]["top"], r["cerca"]["bottom"] + 120,
                             "la lista e' finita sotto la scheda: colonna sinistra vuota")
        self.assertLess(r["lista"]["top"], r["dett"]["bottom"],
                        "la lista non comincia mentre la scheda e' a schermo")

    def test_mobile_impila_dettaglio_sopra_la_lista(self):
        """Il mobile e' il caso d'uso reale e non cambia: sotto i 1000px niente
        griglia, dettaglio sopra la lista (style.css:313-318, probe_desktop.js:79)."""
        self.viewport(390, 844)
        self.cerca("mario")
        self.apri_riga(0)
        self.assertNotEqual(self.ev("return getComputedStyle(document.getElementById('vista')).display"),
                            "grid", "la griglia desktop e' uscita dalla media query")
        self.assertEqual(self.ev("return getComputedStyle(document.querySelector('main')).maxWidth"),
                         "640px")
        r = self.ev("""
          var q = (s) => { var b = document.querySelector(s).getBoundingClientRect();
                           return {top:b.top,bottom:b.bottom}; };
          return { lista:q('#lista'), dett:q('#risultato') };
        """)
        self.assertLessEqual(r["dett"]["bottom"], r["lista"]["top"] + 1,
                             "sul telefono il dettaglio non e' sopra la lista")
        self.assertEqual(len(self.marcate()), 1)

    def test_nessun_overflow_orizzontale(self):
        """Il suffisso delle edizioni ha allargato la pagina fino a 472px di
        scrollWidth: su un telefono la colonna del prezzo usciva dallo schermo.
        Si misura a 320 e 390, con e senza scheda aperta."""
        for w, h in ((320, 800), (390, 844)):
            for q in ("ab", "minecraft dungeons"):
                with self.subTest(larghezza=w, query=q):
                    self.viewport(w, h)
                    self.cerca(q)
                    self.assertGreater(self.n_righe(), 0, "controllo a vuoto")
                    m = self.ev("return [window.innerWidth, document.documentElement.clientWidth,"
                                " document.documentElement.scrollWidth]")
                    self.assertLessEqual(m[2], m[1] + 1,
                                         f"overflow orizzontale a {w}px con «{q}»: {m}")
                    self.apri_riga(0)
                    m2 = self.ev("return [window.innerWidth, document.documentElement.clientWidth,"
                                 " document.documentElement.scrollWidth]")
                    self.assertLessEqual(m2[2], m2[1] + 1,
                                         f"la scheda manda in overflow a {w}px: {m2}")


class TestSegniVisivi(CasoBrowser):
    def test_il_suffisso_che_distingue_le_edizioni_e_visibile(self):
        """«Minecraft Dungeons Hero Edition» / «Ultimate»: la parola che cambia ha
        una riga propria e un peso maggiore. Era la PRIMA cosa a sparire in tre
        correzioni fallite, e «III» vs «IV» rendevano lo stesso testo (style.css:246-277)."""
        self.viewport(1200, 900)
        self.cerca("minecraft dungeons")
        self.assertGreater(self.conteggio("#lista .t-attr"), 0, "nessun suffisso evidenziato")
        d = self.ev("""
          var t = document.querySelector('#lista .t-attr');
          var p = t.closest('.riga-titolo').querySelector('.prefisso');
          var rt = t.getBoundingClientRect(), rp = p.getBoundingClientRect();
          var s = getComputedStyle(t);
          return { testo:t.textContent.trim(), display:s.display, colore:s.color,
                   peso:parseInt(s.fontWeight,10), larghezza:rt.width,
                   riga_propria: rt.top >= rp.bottom - 1 };
        """)
        self.assertIn(d["testo"], ("Hero Edition", "Ultimate Edition"))
        self.assertEqual(d["display"], "block", "il suffisso deve stare su riga propria")
        self.assertGreater(d["larghezza"], 0, "il suffisso e' clippato a larghezza zero")
        self.assertTrue(d["riga_propria"], "il suffisso e' finito sulla riga del prefisso")
        self.assertEqual(d["colore"], "rgb(238, 242, 246)", "il suffisso deve usare --testo")
        self.assertGreaterEqual(d["peso"], 600)

    def test_cifra_vuota_mostra_il_segno_neutro_non_una_parola(self):
        """Senza listino fisico la cella mostra «—», mai una parola: una parola al
        posto di un numero si legge come un valore (app.js:199-207, 658-659)."""
        self.viewport(390, 844)
        self.cerca("1971 project helios")
        vuote = self.els("#lista .cifra.vuota")
        self.assertTrue(vuote, "nessuna riga senza listino fisico trovata")
        c = vuote[0]
        testo = c.text.strip()
        self.assertTrue(testo, "la cifra vuota non mostra nulla")
        self.assertEqual(ord(testo[0]), 8212, "il segno neutro e' il trattino lungo")
        self.assertIsNone(re.search(r"[A-Za-z]", testo), "una parola e' finita in una cella di prezzo")
        self.assertEqual(c.find_elements(By.CSS_SELECTOR, ".fonte-mini"), [],
                         "una cella senza numero non deve avere una fonte")
        stile = self.driver.execute_script("var s=getComputedStyle(arguments[0]);"
                                           "return {c:s.color, p:parseInt(s.fontWeight,10)}", c)
        self.assertEqual(stile["c"], "rgb(154, 167, 180)", "il segno vuoto deve essere tenue")
        self.assertLessEqual(stile["p"], 400)

    def test_badge_regione_solo_quando_e_diversente(self):
        """`EUR` e' su 2346 giochi su 2356: un badge identico su ogni riga e' rumore.
        Si mostra solo la regione che sorprende (app.js:670-678)."""
        self.viewport(390, 844)
        self.cerca("adam wolfe")
        self.assertEqual(self.leggi("#lista .plat-mini .regione"), "USA")
        self.cerca("minecraft")
        self.assertEqual(self.conteggio("#lista .regione"), 0,
                         "la regione europea non deve comparire come badge")

    def test_bersagli_tattili_almeno_44px(self):
        """Linea guida Apple: 44px. «azzera» era 46x23, ed e' distruttivo; in negozio
        si tocca con una mano sola (style.css:221-236)."""
        self.viewport(390, 844)
        self.cerca("mario")
        self.apri_riga(0)
        attesi = {
            "#q": ("#q", 44),
            "#btn-scanner": ("#btn-scanner", 44),
            "#btn-foto": ("#btn-foto", 44),
            "#lista button": ("#lista button", 44),
            "#chiudi-scheda": ("#chiudi-scheda", 44),
            "#storico button.azzera": ("#storico button.azzera", 44),
            "#storico ul button": ("#storico ul button", 44),
        }
        for nome, (css, minimo) in attesi.items():
            with self.subTest(bersaglio=nome):
                e = self.el(css)
                r = e.rect
                self.assertGreaterEqual(r["height"], minimo,
                                        f"{nome} alto {r['height']}px (minimo {minimo})")
                self.assertGreaterEqual(r["width"], minimo,
                                        f"{nome} largo {r['width']}px (minimo {minimo})")


# ============================================================ accessibilita'
class TestAccessibilita(CasoBrowser):
    def test_lingua_e_titolo_della_pagina(self):
        """3.1.1 / 2.4.2: un lettore di schermo deve sapere la lingua e la pagina."""
        self.assertEqual(self.ev("return document.documentElement.lang"), "it")
        self.assertIn("Prezzi Switch", self.driver.title)

    def test_nomi_accessibili_dei_controlli(self):
        """4.1.2: il campo e i pulsanti devono avere un nome, non solo un aspetto."""
        self.assertEqual(self.driver.find_element(By.ID, "q").get_attribute("aria-label"),
                         "Cerca un gioco per titolo o codice a barre")
        self.assertEqual(self.driver.find_element(By.ID, "q").get_attribute("role"), "searchbox")
        self.assertEqual(self.driver.find_element(By.ID, "btn-scanner").accessible_name.strip(),
                         "Scansiona")
        self.assertEqual(self.driver.find_element(By.ID, "btn-foto").accessible_name.strip(),
                         "Da una foto")
        self.cerca("mario")
        self.apri_riga(0)
        self.assertIn("Risultati", self.driver.find_element(By.ID, "chiudi-scheda").accessible_name)

    def test_regioni_live_dichiarate(self):
        """4.1.3: i risultati che compaiono si annunciano. `#conteggio` ha anche
        role=status; gli altri portano solo aria-live (template.html:31-37)."""
        for i in ("risultato", "conteggio", "lista", "storico"):
            self.assertEqual(self.driver.find_element(By.ID, i).get_attribute("aria-live"),
                             "polite", f"#{i} non e' una live region")
        self.assertEqual(self.driver.find_element(By.ID, "conteggio").get_attribute("role"),
                         "status")

    def test_ordine_di_tabulazione_del_campo_e_dei_pulsanti(self):
        """2.1.1 / 2.4.3: da tastiera si arriva al campo, poi a Scansiona, poi a
        «Da una foto», nell'ordine visivo, senza fermate fantasma."""
        self.driver.execute_script("document.getElementById('q').focus()")
        q = self.driver.find_element(By.ID, "q")
        q.send_keys(Keys.TAB)
        self.ferma(0.1)
        self.assertEqual(self.ev("return document.activeElement.id"), "btn-scanner")
        self.driver.switch_to.active_element.send_keys(Keys.TAB)
        self.ferma(0.1)
        self.assertEqual(self.ev("return document.activeElement.id"), "btn-foto")

    def test_invio_su_una_riga_apre_la_scheda(self):
        """2.1.1: scegliere un gioco e' l'azione centrale e deve funzionare senza
        mouse: le righe sono <button> native (app.js:679)."""
        self.viewport(390, 844)
        self.cerca("zelda")
        riga = WebDriverWait(self.driver, 5).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "#lista button")))
        riga.send_keys(Keys.ENTER)
        self.ferma(0.3)
        self.assertTrue(self.scheda_aperta())
        self.assertTrue(self.leggi("#risultato .intestazione h2").strip())

    def test_invio_su_chiudi_riporta_ai_risultati(self):
        """2.1.1: anche il ritorno deve essere da tastiera, e il fuoco torna al campo."""
        self.viewport(390, 844)
        self.cerca("zelda")
        self.apri_riga(0)
        self.driver.find_element(By.ID, "chiudi-scheda").send_keys(Keys.ENTER)
        self.ferma(0.3)
        self.assertEqual(self.conteggio("#chiudi-scheda"), 0)
        self.assertEqual(self.ev("return document.activeElement.id"), "q")


# ============================================================ lo storico
class TestStorico(CasoBrowser):
    def test_azzera_svuota_elenco_e_mostra_il_vuoto(self):
        """Lo storico e' locale e si cancella: il pulsante non deve fare nulla in
        silenzio (app.js:754-760)."""
        self.viewport(1200, 900)
        self.cerca("mario")
        self.apri_riga(0)
        self.assertGreater(self.conteggio("#storico ul button"), 0)
        self.el("#storico button.azzera").click()
        WebDriverWait(self.driver, 5).until(EC.alert_is_present())
        self.driver.switch_to.alert.accept()
        self.ferma(0.3)
        self.assertEqual(self.conteggio("#storico ul button"), 0)
        self.assertTrue(self.ha("#storico .vuoto"))
        self.assertIn("CARTUCCE VISTE", self.leggi("#storico .storico-testa h3").upper())
        if self.con_memoria():
            self.assertEqual(self.ev("return localStorage.getItem('switch-prezzi:storico:v2')"), "[]")


if __name__ == "__main__":
    unittest.main()
