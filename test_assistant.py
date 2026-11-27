"""Tests unitaires hors ligne de assistant.py (parseurs, dates, garde-fou, statuts).

    python test_assistant.py
    python -m unittest discover -v
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Tests hermétiques : une fausse clé est posée AVANT l'import (python-dotenv ne remplace pas
# une variable déjà définie, la vraie clé du .env n'est donc jamais chargée) et tout accès
# réseau est coupé pendant les tests.
os.environ["OPENROUTER_API_KEY"] = "test-offline"
os.environ["DISABLE_GUARD"] = "1"

import requests  # noqa: E402

import assistant  # noqa: E402

_NET_PATCH = patch.object(requests.Session, "post", side_effect=AssertionError("accès réseau interdit en test"))


def setUpModule() -> None:
    _NET_PATCH.start()


def tearDownModule() -> None:
    _NET_PATCH.stop()

ROOT = Path(__file__).resolve().parent


class TestAssistant(unittest.TestCase):
    def test_load_articles_preambles_and_subarticles(self) -> None:
        self.assertIn("CG préambule", assistant.ARTICLES)
        self.assertIn("1er janvier 2026", assistant.ARTICLES["CG préambule"])
        self.assertIn("Avenant préambule", assistant.ARTICLES)
        self.assertIn("1er juillet 2026", assistant.ARTICLES["Avenant préambule"])
        for i in range(1, 14):
            self.assertIn(f"CG art. {i}", assistant.ARTICLES)
        for i in range(1, 4):
            self.assertIn(f"Avenant art. {i}", assistant.ARTICLES)
        self.assertIn("40 € par jour", assistant.ARTICLES["CG art. 4.4"])
        self.assertIn("150 € par année civile", assistant.ARTICLES["Avenant art. 2"])
        self.assertIn("s'imputent sur le forfait annuel", assistant.ARTICLES["Avenant art. 2"])

    def test_normalize_sources_variants_and_no_unit_bleed(self) -> None:
        self.assertEqual(assistant.normalize_sources(["Avenant n° 1 art. 2"]), ["Avenant art. 2"])
        self.assertEqual(assistant.normalize_sources(["CG, art. 4.4"]), ["CG art. 4.4"])
        self.assertEqual(assistant.normalize_sources(["Conditions générales art. 4.4"]), ["CG art. 4.4"])
        self.assertEqual(
            assistant.normalize_sources("CG art. 7.2, 7.4 et 9"),
            ["CG art. 7.2", "CG art. 7.4", "CG art. 9"],
        )
        self.assertEqual(
            assistant.normalize_sources(["CG préambule", "Avenant n°1 préambule"]),
            ["CG préambule", "Avenant préambule"],
        )
        self.assertEqual(assistant.normalize_sources(["CG art. 4.4.9"]), ["CG art. 4.4.9"])
        self.assertEqual(
            assistant.normalize_sources("Selon CG art. 4.4, 55 € par jour (15 jours en psy)."),
            ["CG art. 4.4"],
        )

    def test_parse_year_months_and_care_month(self) -> None:
        self.assertEqual(assistant.parse_year_months("2026-09"), [(2026, 9)])
        self.assertEqual(assistant.parse_year_months("hospitalisé le 15/08/2026"), [(2026, 8)])
        self.assertEqual(
            assistant.parse_year_months("du 25 juin au 5 juillet 2026"),
            [(2026, 6), (2026, 7)],
        )
        self.assertEqual(
            assistant.parse_year_months("du 25 juin au 1er juillet 2026"),
            [(2026, 6), (2026, 7)],
        )
        self.assertEqual(
            assistant.care_month(
                "Mon contrat a pris effet en mars 2026. Hospitalisation le 14/09/2026."
            ),
            (2026, 9),
        )
        self.assertEqual(
            assistant.care_month("Soins en mars 2026, réclamation en septembre 2026."),
            (2026, 3),
        )

    def test_deterministic_checks_unknown_and_explicit_pre2026(self) -> None:
        res_unknown = {
            "reponse": "Selon CG art. 4.4.9, c'est couvert.",
            "sources": ["CG art. 4.4.9"],
            "statut": assistant.STATUT_OK,
            "date_soins": "",
        }
        al_unk = assistant.deterministic_checks("Chambre ?", res_unknown)
        self.assertEqual(res_unknown["statut"], assistant.STATUT_NC)
        self.assertEqual(res_unknown["sources"], [])
        self.assertTrue(any("sources inexistantes" in a for a in al_unk))
        self.assertTrue(any("référence inexistante" in a for a in al_unk))

        res_pre2026 = {
            "reponse": "40 € par jour.",
            "sources": ["CG art. 4.4"],
            "statut": assistant.STATUT_OK,
            "date_soins": "2025-12",
        }
        al_2025 = assistant.deterministic_checks("Chambre en décembre 2025 ?", res_pre2026)
        self.assertEqual(res_pre2026["statut"], assistant.STATUT_NC)
        self.assertEqual(res_pre2026["sources"], [])
        self.assertNotIn("40 €", res_pre2026["reponse"])
        self.assertTrue(any("01/01/2026" in a for a in al_2025))

    def test_non_care_pre2026_dates_do_not_corrupt_valid_answers(self) -> None:
        cases = [
            (
                "Un enfant né en mai 2016 peut-il avoir un équipement optique par an ?",
                "Oui, un bénéficiaire de moins de 16 ans a droit à un équipement par an.",
                ["CG art. 6.1"],
            ),
            (
                "Un adulte a acheté ses dernières lunettes en mars 2024. Peut-il en avoir de nouvelles ?",
                "Oui, le délai de deux ans entre deux équipements est respecté.",
                ["CG art. 6.1"],
            ),
            (
                "Un client a souscrit son contrat en décembre 2025. Quel est le plafond dentaire ?",
                "1 200 € par année civile et par bénéficiaire.",
                ["CG art. 7.2"],
            ),
        ]
        for q, rep, srcs in cases:
            res = {"reponse": rep, "sources": list(srcs), "statut": assistant.STATUT_OK, "date_soins": ""}
            alerts = assistant.deterministic_checks(q, res)
            self.assertEqual(res["statut"], assistant.STATUT_OK, msg=q)
            self.assertEqual(res["sources"], srcs, msg=q)
            self.assertEqual(alerts, [], msg=q)

    def test_temporal_alerts_and_multiturn_history(self) -> None:
        res_h1_avenant = {
            "reponse": "55 € par jour en mars 2026.",
            "sources": ["CG art. 4.4", "Avenant art. 1"],
            "statut": assistant.STATUT_OK,
            "date_soins": "2026-03",
        }
        al_h1 = assistant.deterministic_checks("Chambre en mars 2026 ?", res_h1_avenant)
        self.assertTrue(any("avant le 01/07/2026" in a for a in al_h1))

        res_undated = {
            "reponse": "40 € par jour.",
            "sources": ["CG art. 4.4"],
            "statut": assistant.STATUT_OK,
            "date_soins": "",
        }
        al_undated = assistant.deterministic_checks("Tarif chambre particulière ?", res_undated)
        self.assertTrue(any("date de soins absente" in a for a in al_undated))

        # « 40 jours » ne doit pas déclencher une fausse alerte de tarif 40 €
        res_days_only = {
            "reponse": "40 jours d'hospitalisation : 40 € avant juillet et 55 € à partir de juillet.",
            "sources": ["CG art. 4.4", "Avenant art. 1"],
            "statut": assistant.STATUT_OK,
            "date_soins": "",
        }
        self.assertEqual(assistant.deterministic_checks("Tarif chambre ?", res_days_only), [])

        # Suite multi-tours hérite de la date de soins de l'historique
        history = [
            (
                "Chambre particulière en septembre 2026 ?",
                json.dumps({"date_soins": "2026-09", "reponse": "55 €", "sources": ["CG art. 4.4", "Avenant art. 1"], "statut": assistant.STATUT_OK}),
            )
        ]
        res_followup = {
            "reponse": "55 € par jour dans la limite de 15 jours en psychiatrie.",
            "sources": ["CG art. 4.4", "Avenant art. 1"],
            "statut": assistant.STATUT_OK,
            "date_soins": "",
        }
        self.assertEqual(
            assistant.deterministic_checks("Et en établissement psychiatrique ?", res_followup, history=history),
            [],
        )

    def test_answer_guard_block_status_preamble_and_error(self) -> None:
        with (
            patch.object(
                assistant,
                "ask_chat",
                return_value={
                    "date_soins": "2026-10",
                    "reponse": "1 375 € remboursés pour les 25 jours.",
                    "sources": ["CG art. 4.4", "Avenant art. 1"],
                    "statut": "RÉPONDU",
                },
            ),
            patch.object(assistant, "guard_check", return_value=0.05),
            patch.object(assistant, "BLOCK_ON_GUARD", True),
        ):
            ans_blocked = assistant.answer("25 jours en psy en octobre 2026 ?")
            self.assertEqual(ans_blocked.statut, assistant.STATUT_NC)
            self.assertTrue(ans_blocked.bloque_garde_fou)
            self.assertEqual(ans_blocked.sources, [])
            self.assertNotIn("1 375", ans_blocked.reponse)
            self.assertIn("1 375", ans_blocked.reponse_brute)
            self.assertTrue(any("garde-fou sous le seuil" in a for a in ans_blocked.alertes))

        with (
            patch.object(
                assistant,
                "ask_chat",
                return_value={
                    "date_soins": "",
                    "reponse": "70 ans au plus.",
                    "sources": ["CG art. 2.1"],
                    "statut": "REPONDU",
                },
            ),
            patch.object(assistant, "guard_check", return_value=0.98),
        ):
            ans_accent = assistant.answer("Âge max ?")
            self.assertEqual(ans_accent.statut, assistant.STATUT_OK)

        with (
            patch.object(
                assistant,
                "ask_chat",
                return_value={
                    "date_soins": "",
                    "reponse": "Oui, 500 € accordés.",
                    "sources": ["CG art. 7.4"],
                    "statut": "STATUT_INCONNU",
                },
            ),
            patch.object(assistant, "guard_check", return_value=0.99),
        ):
            ans_bad_statut = assistant.answer("Implants ?")
            self.assertEqual(ans_bad_statut.statut, assistant.STATUT_NC)
            self.assertEqual(ans_bad_statut.sources, [])
            self.assertNotIn("500", ans_bad_statut.reponse)

        with (
            patch.object(
                assistant,
                "ask_chat",
                return_value={
                    "date_soins": "",
                    "reponse": "Les CG entrent en vigueur au 1er janvier 2026.",
                    "sources": ["CG préambule"],
                    "statut": "RÉPONDU",
                },
            ),
            patch.object(assistant, "guard_check", return_value=0.99),
        ):
            ans_preamble = assistant.answer("Date d'entrée en vigueur des CG ?")
            self.assertEqual(ans_preamble.statut, assistant.STATUT_OK)
            self.assertEqual(ans_preamble.sources, ["CG préambule"])

        with patch.object(assistant, "ask_chat", side_effect=RuntimeError("timeout")):
            ans_err = assistant.answer("Test panne ?")
            self.assertEqual(ans_err.statut, assistant.STATUT_NC)
            self.assertIn("erreur technique", ans_err.alertes)

    def test_ask_chat_sets_max_tokens_and_cli_help_is_offline(self) -> None:
        captured: dict = {}

        def fake_post(path: str, payload: dict, timeout: float = 120, retries: int = 3, deadline=None) -> dict:
            captured["path"] = path
            captured["payload"] = payload
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "date_soins": "",
                                    "reponse": "70 ans au plus.",
                                    "sources": ["CG art. 2.1"],
                                    "statut": assistant.STATUT_OK,
                                }
                            )
                        }
                    }
                ]
            }

        with patch.object(assistant, "_post", side_effect=fake_post):
            out = assistant.ask_chat("Âge max ?")
        self.assertEqual(out["statut"], assistant.STATUT_OK)
        self.assertEqual(captured["payload"]["max_tokens"], assistant.MAX_TOKENS)
        self.assertLess(captured["payload"]["max_tokens"], assistant.MAX_TOKENS_RETRY)

        self.assertEqual(captured["payload"]["provider"], {"require_parameters": True})
        enum = captured["payload"]["response_format"]["json_schema"]["schema"]["properties"]["sources"]["items"]["enum"]
        self.assertEqual(set(enum), set(assistant.ARTICLES))

        env = {**os.environ, "OPENROUTER_API_KEY": "test-offline"}
        proc = subprocess.run(
            [sys.executable, str(ROOT / "assistant.py"), "--help"],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--fast", proc.stdout)


class TestCorrectifsRevue(unittest.TestCase):
    """Régressions trouvées en revue : chacune a échoué avant correction."""

    def test_normalize_sources_thousands_and_reversed_form(self) -> None:
        # « 2 000 € » ne doit pas créer un « CG art. 2 » fantôme (qui existe et passerait le contrôle)
        self.assertEqual(assistant.normalize_sources("CG art. 7.2 et 2 000 €"), ["CG art. 7.2"])
        self.assertEqual(assistant.normalize_sources("CG art. 4.4 et 1 200 €"), ["CG art. 4.4"])
        # forme inversée : ne doit pas vider les sources (ce qui transformerait une bonne réponse en refus)
        self.assertEqual(assistant.normalize_sources("Article 4.4 des CG"), ["CG art. 4.4"])
        self.assertEqual(assistant.normalize_sources("l'article 2 de l'avenant"), ["Avenant art. 2"])

    def test_care_month_clause_stops_at_conjunction(self) -> None:
        self.assertEqual(
            assistant.care_month("J'ai adhéré en mars 2026 et suis hospitalisé en septembre 2026."),
            (2026, 9),
        )
        self.assertEqual(
            assistant.care_month(
                "Il signe son bulletin et paie sa première cotisation le 10 mai 2026. "
                "Le 20 mai 2026, il est hospitalisé."
            ),
            (2026, 5),
        )

    def test_no_source_fallback_keeps_raw_text_for_audit(self) -> None:
        res = {"reponse": "Oui, 300 €.", "sources": [], "statut": assistant.STATUT_OK, "date_soins": ""}
        assistant.deterministic_checks("Question ?", res)
        self.assertEqual(res["statut"], assistant.STATUT_NC)
        self.assertEqual(res["reponse_brute"], "Oui, 300 €.")

    @staticmethod
    def _chat_payload(finish_reason: str = "stop") -> dict:
        return {
            "model": "google/gemini-4-carbon-20261110",
            "provider": "Google",
            "usage": {"prompt_tokens": 4000, "completion_tokens": 300, "cost": 0.011},
            "choices": [{
                "finish_reason": finish_reason,
                "message": {"content": json.dumps({
                    "date_soins": "", "reponse": "70 ans au plus.",
                    "sources": ["CG art. 2.1"], "statut": assistant.STATUT_OK,
                })},
            }],
        }

    def test_truncated_output_is_retried_once_with_higher_cap(self) -> None:
        calls: list[int] = []

        def fake_post(path, payload, timeout=120, retries=3, deadline=None):
            calls.append(payload["max_tokens"])
            return self._chat_payload("length" if len(calls) == 1 else "stop")

        with patch.object(assistant, "_post", side_effect=fake_post):
            out = assistant.ask_chat("Âge max ?")
        self.assertEqual(calls, [assistant.MAX_TOKENS, assistant.MAX_TOKENS_RETRY])
        self.assertEqual(out["_meta"]["fournisseur"], "Google")
        self.assertAlmostEqual(out["_meta"]["cout_usd"], 0.011)

        with patch.object(assistant, "_post", return_value=self._chat_payload("length")):
            with self.assertRaisesRegex(RuntimeError, "tronquée"):
                assistant.ask_chat("Âge max ?")

    def test_post_retries_transient_but_not_definitive_errors(self) -> None:
        def resp(status: int, body: dict | None = None, bad_json: bool = False) -> MagicMock:
            r = MagicMock(status_code=status, text="corps", headers={})
            r.json.side_effect = ValueError("JSON illisible") if bad_json else None
            r.json.return_value = body or {}
            return r

        sess = MagicMock()
        sess.post.side_effect = [resp(503), resp(200, bad_json=True), resp(200, {"ok": True})]
        with patch.object(assistant, "_session", return_value=sess), patch.object(assistant.time, "sleep"):
            self.assertEqual(assistant._post("/x", {}, retries=3), {"ok": True})
        self.assertEqual(sess.post.call_count, 3)

        sess = MagicMock()
        sess.post.side_effect = [resp(401)]
        with patch.object(assistant, "_session", return_value=sess):
            with self.assertRaises(assistant.ApiError):
                assistant._post("/x", {}, retries=3)
        self.assertEqual(sess.post.call_count, 1)

    def test_post_respects_overall_deadline(self) -> None:
        sess = MagicMock()
        with patch.object(assistant, "_session", return_value=sess):
            with self.assertRaises(TimeoutError):
                assistant._post("/x", {}, deadline=time.monotonic() - 1)
        sess.post.assert_not_called()

    def test_hard_timeout_even_if_server_keeps_connection_alive(self) -> None:
        # Simule un serveur qui maintient la connexion ouverte sans jamais finir de répondre.
        sess = MagicMock()
        sess.post.side_effect = lambda *a, **k: time.sleep(5)
        t0 = time.monotonic()
        with patch.object(assistant, "_session", return_value=sess):
            with self.assertRaises(RuntimeError):
                assistant._post("/x", {}, retries=1, deadline=time.monotonic() + 1.2)
        self.assertLess(time.monotonic() - t0, 2.5)

    def test_guard_unavailable_is_flagged_not_silent(self) -> None:
        ok = {"date_soins": "", "reponse": "70 ans au plus.", "sources": ["CG art. 2.1"], "statut": "RÉPONDU"}
        with (
            patch.object(assistant, "ask_chat", return_value=dict(ok)),
            patch.object(assistant, "guard_check", return_value=None),
            patch.object(assistant, "guard_enabled", return_value=True),
        ):
            a = assistant.answer("Âge max ?")
        self.assertEqual(a.statut, assistant.STATUT_OK)  # pas de blocage…
        self.assertIn(assistant.GUARD_UNAVAILABLE_ALERT, a.alertes)  # …mais signalée
        self.assertTrue(a.signale)

        with (
            patch.object(assistant, "ask_chat", return_value=dict(ok)),
            patch.object(assistant, "guard_check", return_value=None),
            patch.object(assistant, "guard_enabled", return_value=False),
        ):
            a = assistant.answer("Âge max ?")
        self.assertNotIn(assistant.GUARD_UNAVAILABLE_ALERT, a.alertes)

    def test_fast_mode_keeps_token_budget(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DEADLINE_S", None)
            assistant.apply_fast_mode()
            self.assertEqual(os.environ["REASONING_EFFORT"], "low")
            self.assertEqual(os.environ["DEADLINE_S"], "45")
        self.assertGreaterEqual(assistant.MAX_TOKENS, 8192)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(verbosity=2)
