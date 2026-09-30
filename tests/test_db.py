import os, sqlite3, subprocess, tempfile, unittest
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = os.path.join(BASE, "db", "schema.sql")

def nuovo_db():
    p = tempfile.mktemp(suffix=".sqlite")
    c = sqlite3.connect(p)
    c.executescript(open(SCHEMA, encoding="utf-8").read())
    return c

class TestSchema(unittest.TestCase):
    def test_user_version_e_1(self):
        self.assertEqual(nuovo_db().execute("PRAGMA user_version").fetchone()[0], 1)

    def test_cart_id_rifiuta_un_nome_di_editore(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,cart_id)"
                      " VALUES('nsw1:x','nsw1','X','x','provvisoria','Silver Lining Interactive')")

    def test_codice_nintendo_puo_ripetersi_sulla_stessa_piattaforma(self):
        """Il codice identifica il gioco, non l'uscita: 3 uscite di Human: Fall Flat lo condividono."""
        c = nuovo_db()
        ins = ("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave,"
               "codice_nintendo) VALUES(?,?,?,?,?,?,?)")
        c.execute(ins, ("nsw1:AFJWA", "nsw1", "Human: Fall Flat", "human fall flat",
                        "confermata", "codice", "AFJWA"))
        c.execute(ins, ("nsw1:AFJWA:2020-10-02", "nsw1", "Human: Fall Flat Anniversary Edition",
                        "human fall flat anniversary edition", "confermata", "codice+data", "AFJWA"))
        n = c.execute("SELECT count(*) FROM gioco WHERE codice_nintendo='AFJWA'").fetchone()[0]
        self.assertEqual(n, 2)

    def test_identita_chiave_fuori_enum_rifiutata(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                      " VALUES('nsw1:x','nsw1','X','x','confermata','magia')")

    def test_tipo_osservazione_fuori_enum_rifiutato(self):
        c = nuovo_db()
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                  " VALUES('nsw1:a','nsw1','A','a','confermata','provvisoria')")
        c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('x','X','listino')")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO osservazione(gioco_uid,tipo,fonte) VALUES('nsw1:a','prezzo_magico','x')")

    def test_data_in_formato_libero_rifiutata(self):
        c = nuovo_db()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,data_uscita)"
                      " VALUES('nsw1:a','nsw1','A','a','confermata','22/03/2025')")

    def test_unicita_osservazione(self):
        c = nuovo_db()
        c.execute("INSERT INTO gioco(uid,piattaforma,titolo,titolo_norm,stato_identita,identita_chiave)"
                  " VALUES('nsw1:a','nsw1','A','a','confermata','provvisoria')")
        c.execute("INSERT INTO fonte(fonte_id,nome,tipo) VALUES('x','X','listino')")
        ins = "INSERT INTO osservazione(gioco_uid,tipo,valore,fonte,data_lettura) VALUES('nsw1:a','listino_fisico',9.9,'x','2026-09-22')"
        c.execute(ins)
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute(ins)

if __name__ == "__main__":
    unittest.main()
