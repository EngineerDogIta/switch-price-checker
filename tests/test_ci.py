"""I file di GitHub (workflow, Issue Form) sono una superficie silenziosa: un errore di
YAML non si vede in locale, GitHub lo scopre solo al push (o, per una Issue Form, mostra
un modulo rotto all'utente). Qui si valida che siano YAML corretto e che i pezzi che
devono combaciare combacino davvero.

PyYAML e' una dipendenza SOLO di sviluppo (requirements-dev.txt). Senza, i test che lo
usano si saltano: la suite normale resta a sola libreria standard.
"""
import glob, json, os, unittest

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

    def test_la_pubblicazione_dipende_dal_gate(self):
        """`pages.yml` PUBBLICA su GitHub Pages. Se il gate girasse solo in `test.yml`, i due
        workflow partirebbero IN PARALLELO sullo stesso `push` e un gate rosso non fermerebbe
        il deploy — e' esattamente quello che succedeva: `pages.yml` caricava `app/` senza
        controllare nulla. Due cose da fissare, entrambe silenziose:

        1. la dipendenza va dichiarata DENTRO `pages.yml`, perche' `needs` NON attraversa i
           workflow (GitHub Actions non lo supporta): un `needs` verso un job di un altro file
           non bloccherebbe niente, e sembrerebbe giusto leggendolo;
        2. chi carica l'artefatto (`upload-pages-artifact`) deve dipendere dal gate.
        """
        d = self.carica("pages.yml")
        jobs = d.get("jobs", {})
        self.assertIn("gate", jobs, "pages.yml non ha un job `gate` che esegue il gate")
        self.assertIn("verify.py", json.dumps(jobs["gate"]),
                      "il job `gate` di pages.yml non esegue verify.py")
        pubblicatori = [n for n, v in jobs.items()
                        if any("upload-pages-artifact" in str(s.get("uses", ""))
                               for s in (v.get("steps") or []))]
        self.assertTrue(pubblicatori, "nessun job di pages.yml carica l'artefatto")
        for n in pubblicatori:
            self.assertEqual(jobs[n].get("needs"), "gate",
                             f"`{n}` carica l'artefatto senza dipendere dal gate: "
                             "la CI pubblicherebbe un artefatto non verificato")
        # `needs` puo' puntare solo a job dello STESSO file.
        for n, v in jobs.items():
            b = v.get("needs")
            for x in ([b] if isinstance(b, str) else (b or [])):
                self.assertIn(x, jobs,
                              f"`{n}` ha needs: {x}, che non e' un job di questo file "
                              "(needs non attraversa i workflow)")


if __name__ == "__main__":
    unittest.main()
