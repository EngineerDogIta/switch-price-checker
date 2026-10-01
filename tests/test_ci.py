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

    def test_rigenera_usa_contenuti_in_scrittura_e_serializza(self):
        d = self.carica("rigenera-db.yml")
        self.assertEqual(d["permissions"].get("contents"), "write")
        self.assertIn("concurrency", d, "senza concurrency due run scrivono lo stesso binario")

    def test_valida_non_scrive_e_gira_sui_fork(self):
        """Il gate delle PR non deve avere permessi di scrittura: cosi' e' sicuro anche
        per le PR da fork, dove non arrivano segreti. E non deve usare
        `pull_request_target`, che eseguirebbe codice di fork con accesso ai segreti."""
        d = self.carica("valida-modifiche.yml")
        self.assertEqual(d["permissions"].get("contents"), "read")
        trigger = d.get(True, d.get("on"))
        self.assertIn("pull_request", trigger)
        self.assertNotIn("pull_request_target", trigger,
                         "pull_request_target con checkout di codice fork espone segreti")

    def test_genera_modifica_e_innescato_da_una_etichetta_esistente(self):
        d = self.carica("genera-modifica.yml")
        trigger = d.get(True, d.get("on"))
        self.assertIn("issues", trigger)
        testo = open(os.path.join(BASE, ".github", "workflows", "genera-modifica.yml"),
                     encoding="utf-8").read()
        self.assertIn("modifica-gioco", testo)

    def test_l_issue_form_e_l_etichetta_del_workflow_coincidono(self):
        """Un rename dell'etichetta nella Issue Form senza aggiornare il workflow
        spegnerebbe la generazione in silenzio: qui si verifica che combacino."""
        p = os.path.join(BASE, ".github", "ISSUE_TEMPLATE", "correzione-gioco.yml")
        with open(p, encoding="utf-8") as f:
            form = yaml.safe_load(f)
        etichette = form.get("labels") or []
        self.assertTrue(etichette, "la Issue Form non dichiara etichette")
        workflow = open(os.path.join(BASE, ".github", "workflows", "genera-modifica.yml"),
                        encoding="utf-8").read()
        for etichetta in etichette:
            self.assertIn(etichetta, workflow,
                          f"l'etichetta {etichetta!r} della Issue Form non compare nel workflow")


if __name__ == "__main__":
    unittest.main()
