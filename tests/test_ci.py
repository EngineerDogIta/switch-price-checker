"""I file di GitHub (workflow, Issue Form) sono una superficie silenziosa: un errore di
YAML non si vede in locale, GitHub lo scopre solo al push (o, per una Issue Form, mostra
un modulo rotto all'utente). Qui si valida che siano YAML corretto e che i pezzi che
devono combaciare combacino davvero.

PyYAML e' una dipendenza SOLO di sviluppo (requirements-dev.txt). Senza, i test che lo
usano si saltano: la suite normale resta a sola libreria standard.
"""
import glob, os, unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOWS = sorted(glob.glob(os.path.join(BASE, ".github", "workflows", "*.yml")))
ISSUE_FORMS = sorted(glob.glob(os.path.join(BASE, ".github", "ISSUE_TEMPLATE", "*.yml")))

try:
    import yaml
except ImportError:  # pragma: no cover - dipende dall'ambiente
    yaml = None


def _senza_pyyaml():
    return unittest.SkipTest("PyYAML assente: pip install -r requirements-dev.txt")


@unittest.skipIf(yaml is None, "PyYAML non installato")
class TestYamlValido(unittest.TestCase):
    def test_tutti_i_workflow_sono_yaml_valido(self):
        self.assertTrue(WORKFLOWS, "nessun workflow trovato: il percorso e' sbagliato")
        for p in WORKFLOWS:
            with self.subTest(workflow=os.path.basename(p)):
                with open(p, encoding="utf-8") as f:
                    yaml.safe_load(f)

    def test_tutte_le_issue_form_sono_yaml_valido(self):
        self.assertTrue(ISSUE_FORMS, "nessuna Issue Form trovata")
        for p in ISSUE_FORMS:
            with self.subTest(form=os.path.basename(p)):
                with open(p, encoding="utf-8") as f:
                    yaml.safe_load(f)


@unittest.skipIf(yaml is None, "PyYAML non installato")
class TestWorkflowCoerenti(unittest.TestCase):
    def carica(self, nome):
        with open(os.path.join(BASE, ".github", "workflows", nome), encoding="utf-8") as f:
            return yaml.safe_load(f)

    def test_ogni_workflow_ha_un_nome(self):
        for p in WORKFLOWS:
            with open(p, encoding="utf-8") as f:
                d = yaml.safe_load(f)
            self.assertIn("name", d, f"{os.path.basename(p)} senza 'name'")

    def test_ogni_workflow_dichiara_i_permessi(self):
        """Un workflow senza `permissions` riceve il default (spesso `write`): la
        minimizzazione dei permessi e' parte del contratto di sicurezza del repo."""
        for p in WORKFLOWS:
            with open(p, encoding="utf-8") as f:
                d = yaml.safe_load(f)
            self.assertIn("permissions", d, f"{os.path.basename(p)} senza 'permissions'")

    def test_i_workflow_con_sqlite_sono_stati_rimossi(self):
        """Le modifiche sono manuali e il DB SQLite non esiste piu': i workflow che lo
        rigeneravano/validavano (`rigenera-db`, `valida-modifiche`, `genera-modifica`)
        non devono tornare. Se un giorno servisse automazione, va reintrodotta
        consapevolmente, non per residuo."""
        nomi = {os.path.basename(p) for p in WORKFLOWS}
        for vietato in ("rigenera-db.yml", "valida-modifiche.yml", "genera-modifica.yml"):
            self.assertNotIn(vietato, nomi,
                             f"{vietato} usa SQLite/generatore: il canonico e' manuale")

    def test_nessun_workflow_usa_sqlite(self):
        """Nessun workflow deve invocare `db.py`, `importa.py` o `catalogo.sqlite`:
        sarebbero riferimenti a un database rimosso."""
        for p in WORKFLOWS:
            testo = open(p, encoding="utf-8").read()
            for vietato in ("catalogo.sqlite", "scripts/db.py", "importa.py",
                            "applica_modifiche", "stato_db"):
                self.assertNotIn(vietato, testo,
                                 f"{os.path.basename(p)} cita {vietato!r}: DB rimosso")

    def test_il_gate_delle_pr_non_esiste_piu(self):
        """Il gate `valida-modifiche.yml` applicava gli overlay a un DB. Senza DB e con
        modifiche manuali non ha piu' ragione d'essere: il gate e' `scripts/verify.py`
        eseguito da `test.yml`."""
        self.assertFalse(os.path.exists(os.path.join(BASE, ".github", "ISSUE_TEMPLATE",
                                                     "correzione-gioco.yml")),
                         "la Issue Form del generatore non ha piu' un workflow che la consumi")


if __name__ == "__main__":
    unittest.main()
