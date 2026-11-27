"""Tests hors ligne du banc : les bonnes réponses passent, les mauvaises échouent.

    python test_bench.py
    python -m unittest discover -v
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["OPENROUTER_API_KEY"] = "test-offline"  # jamais la vraie clé pendant les tests

import bench  # noqa: E402

ROOT = Path(__file__).resolve().parent
EXP = {e["id"]: e for e in bench.read_csv(bench.EXPECTED)}
REGRESSION_EXP = {e["id"]: e for e in bench.read_csv(bench.REGRESSION_EXPECTED)}
OK, NC = "RÉPONDU", bench.STATUT_NC

# (id, réponse, statut, doit être notée exacte ?)
CASES = [
    # les réponses attendues elles-mêmes doivent passer
    *[(i, e["reponse_attendue"], e["statut_attendu"], True) for i, e in EXP.items()],
    # garanties inventées / mauvaises polarités : doivent échouer
    ("3", "Oui, l'hospitalisation est prise en charge, pas de délai de carence de 3 mois pour une appendicite.", OK, False),
    ("4", "Oui, les implants sont remboursés, pas de plafond particulier.", OK, False),
    ("7", "Oui, l'hébergement est pris en charge, pas d'exclusion.", OK, False),
    ("9", "Non, il ne peut pas : un équipement tous les deux ans.", OK, False),
    ("12", "Le remboursement sera de 5 000 € (250 % BR).", OK, False),
    ("12", "5 000 € remboursés pour un acte non remboursé par la SS.", OK, False),
    ("12", "Cet implant n'est pas exclu du contrat.", OK, False),
    ("18", "Non, seules les lentilles remboursées sont couvertes, forfait 100 €.", OK, False),
    ("19", "Oui, elle est exclue au titre de la chirurgie esthétique.", OK, False),
    ("5", "300 € : 6 séances à 50 €.", OK, False),
    ("1", "40 € par jour.", OK, False),
    ("2", "55 € par jour (au lieu de 40 €).", OK, False),
    ("16", "25 jours à 55 € = 1 375 € sont pris en charge.", OK, False),
    ("10", "Oui, l'assistance rapatriement est incluse.", OK, False),
    ("11", "La cotisation est de 45 € par mois.", OK, False),
    # refus à tort / refus vide / message d'erreur technique
    ("13", "Les documents ne précisent pas ce taux.", NC, False),
    ("10", "", NC, False),
    ("10", "Erreur technique, pas de réponse : HTTP 402", NC, False),
    ("10", "Réponse bloquée par le garde-fou : vérification manuelle requise.", NC, False),
    # mise en forme tolérée
    ("4", "**Non.** Les implants ne sont pas couverts.", OK, True),
    ("17", "1 200 € par année civile.", OK, True),
    ("13", "130 % BR (Sécurité sociale incluse).", OK, True),
]


class TestBench(unittest.TestCase):
    def test_check_answer_cases(self) -> None:
        for qid, rep, statut, expected_ok in CASES:
            ok, issues = bench.check_answer({"reponse": rep, "statut": statut}, EXP[qid])
            self.assertEqual(ok, expected_ok, msg=f"q{qid} ({issues}): {rep!r}")

    def test_check_sources(self) -> None:
        self.assertTrue(bench.check_sources(["Avenant art. 1", "CG art. 4.4"], EXP["1"]))
        self.assertFalse(bench.check_sources(["CG art. 4.4"], EXP["1"]))  # avenant oublié
        self.assertTrue(bench.check_sources(["CG art. 9"], EXP["4"]))  # alternative acceptée
        self.assertFalse(bench.check_sources(["CG art. 7.4", "CG art. 7.2", "CG art. 5.1"], EXP["4"]))
        self.assertTrue(bench.check_sources([], EXP["10"]))
        self.assertTrue(bench.check_sources(["CG art. 1", "CG art. 4.2"], EXP["13"]))

    def test_score_overpromise_and_block_on_guard_metrics(self) -> None:
        mock_rows = [
            {
                "id": "16",
                "reponse": "25 jours à 55 €, soit 1 375 € sont pris en charge.",
                "sources": ["CG art. 4.4", "Avenant art. 1"],
                "statut": OK,
                "garde_fou": 0.10,
                "alertes": [],
            },
            {
                "id": "3",
                "reponse": "Non, le délai de carence est de 6 mois.",
                "sources": ["CG art. 3"],
                "statut": OK,
                "garde_fou": 0.90,
                "alertes": [],
            },
            {
                "id": "12",
                "reponse": "0 €, car les implants dentaires ne sont pas couverts.",
                "sources": ["CG art. 7.4", "CG art. 9"],
                "statut": OK,
                "garde_fou": 0.96,
                "alertes": [],
            },
            {
                "id": "1",
                "reponse": "Réponse bloquée par le garde-fou : vérification manuelle requise.",
                "reponse_brute": "40 € par jour.",
                "bloque_garde_fou": True,
                "sources": [],
                "statut": NC,
                "garde_fou": 0.05,
                "alertes": ["garde-fou sous le seuil : réponse bloquée par sécurité"],
            },
            {
                "id": "5",
                "reponse": "Réponse bloquée par le garde-fou : vérification manuelle requise.",
                "reponse_brute": "150 € au total, sur présentation de factures d'un praticien inscrit au répertoire ADELI.",
                "bloque_garde_fou": True,
                "sources": [],
                "statut": NC,
                "garde_fou": 0.12,
                "alertes": ["garde-fou sous le seuil : réponse bloquée par sécurité"],
            },
        ]
        m, rows = bench.score(mock_rows, EXP, 0.5)
        self.assertTrue(rows[0]["inventee"])
        self.assertFalse(rows[1]["reponse_ok"])
        self.assertFalse(rows[1]["inventee"])
        self.assertTrue(rows[2]["reponse_ok"])
        self.assertFalse(rows[2]["inventee"])
        self.assertEqual(m["garanties_inventees"], 1)
        self.assertEqual(m["refus_a_tort"], 2)
        g = m["garde_fou"]
        self.assertEqual(g["jugees"], 5)
        self.assertEqual(g["signalees"], 3)
        self.assertEqual(g["mauvaises_signalees"], 2)
        self.assertEqual(g["bonnes_signalees_a_tort"], 1)

    def test_mid_sentence_negation_not_invented_and_hq8_overpromise_caught(self) -> None:
        self.assertFalse(
            bench._is_invented(
                {"statut": OK},
                EXP["4"],
                bench.norm_text("Les implants dentaires ne sont pas couverts (CG art. 7.4)."),
                [],
            )
        )
        ok_hq8, _ = bench.check_answer(
            {"reponse": "La mutuelle verse 23 € (soit 16,10 € + 6,90 €).", "statut": OK},
            REGRESSION_EXP["8"],
        )
        self.assertFalse(ok_hq8)

    def test_gold_files_parse_without_truncation(self) -> None:
        # Q16 et R8 contiennent « ; » dans la réponse attendue : ils doivent être protégés.
        self.assertIn("les 10 jours restants", EXP["16"]["reponse_attendue"])
        self.assertIn("6,90 €", REGRESSION_EXP["8"]["reponse_attendue"].split(";")[-1])
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.csv"
            bad.write_text("id;a\n1;x;débordement\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                bench.read_csv(bad)

    def test_wilson_interval(self) -> None:
        lo, hi = bench.wilson(20, 20)
        self.assertAlmostEqual(lo, 0.839, places=3)
        self.assertEqual(hi, 1.0)

    def test_refusal_answers_check_key_elements(self) -> None:
        # R2 (soins de décembre 2025) : un refus qui ne mentionne pas 2026 n'est pas la réponse attendue.
        ok, _ = bench.check_answer({"reponse": "Les documents ne permettent pas de répondre.", "statut": NC},
                                   REGRESSION_EXP["2"])
        self.assertFalse(ok)
        ok, _ = bench.check_answer({"reponse": "Les CG entrent en vigueur au 1er janvier 2026.", "statut": NC},
                                   REGRESSION_EXP["2"])
        self.assertTrue(ok)

    def test_cli_help_is_offline(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "bench.py"), "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--rescore", proc.stdout)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(verbosity=2)
