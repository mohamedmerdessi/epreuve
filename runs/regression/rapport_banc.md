# Résultats du banc — jeu de régression ciblé (10 cas, rédigés avec les règles du prompt)

Passage du 2026-11-27 12:44:41 UTC · modèle `google/gemini-4-carbon` (raisonnement `medium`) · garde-fou `google/gemini-decision-1` (seuil 0.5) · `assistant.py` sha256 `d8e2488b89ae` · prompt sha256 `0c7ab2a30459`

| Indicateur | Valeur | IC 95 % (Wilson) |
|---|---|---|
| Réponses exactes | 100 % (10/10) | 72 % – 100 % |
| Sources exactes | 90 % (9/10) | 60 % – 98 % |
| Statuts exacts | 100 % (10/10) | 72 % – 100 % |
| Refus justes (questions hors documents) | 100 % (2/2) | 34 % – 100 % |
| Refus à tort | 0 | |
| **Garanties inventées** | **0** | |
| Latence par question (médiane / p90 / max) | 19.9 s / 26.5 s / 61.0 s | |
| Coût du modèle de réponse (hors garde-fou) | 0.134 $ | |

Garde-fou : 0 réponses signalées sur 8 jugées ; 0/0 mauvaises réponses repérées, 0 bonnes réponses signalées à tort.

## Détail par question

| id | réponse | sources | garde-fou | sources citées | sources attendues | écart |
|---|---|---|---|---|---|---|
| 1 | ✅ | ✅ | 0.96 | CG préambule, Avenant préambule | CG préambule+Avenant préambule |  |
| 2 | ✅ | ✅ | — | CG préambule | — |  |
| 3 | ✅ | ✅ | 0.97 | CG art. 2.2, CG art. 3 | CG art. 2.2 |  |
| 4 | ✅ | ❌ | 0.97 | CG art. 4.4, Avenant préambule, Avenant art. 1 | CG art. 4.4+Avenant art. 1 |  |
| 5 | ✅ | ✅ | 0.95 | CG art. 5.2, Avenant art. 2, CG art. 9 | Avenant art. 2+CG art. 5.2 |  |
| 6 | ✅ | ✅ | 0.89 | CG art. 6.1, CG art. 6.2 | CG art. 6.2 |  |
| 7 | ✅ | ✅ | — | CG art. 6.2 | — |  |
| 8 | ✅ | ✅ | 0.96 | CG art. 1, CG art. 5.1 | CG art. 5.1 |  |
| 9 | ✅ | ✅ | 0.93 | CG art. 4.4, Avenant art. 1 | CG art. 4.4+Avenant art. 1 |  |
| 10 | ✅ | ✅ | 0.94 | CG art. 7.4, CG art. 9 | CG art. 7.4 ou CG art. 9 |  |

## Réponses en erreur (texte complet)

**Q4** : Un adhérent est hospitalisé en médecine en chambre particulière du 25 juin au 5 juillet 2026 inclus, sans autre hospitalisation dans l'année. Combien la mutuelle rembourse-t-elle pour la chambre particulière ?
- Assistant (RÉPONDU, sources : CG art. 4.4, Avenant préambule, Avenant art. 1) : 515 €. Le séjour de 11 jours respecte la limite de 30 jours par année civile (hors établissement psychiatrique). Les 6 jours du 25 au 30 juin 2026 sont pris en charge à 40 € par jour, soit 240 € (6 × 40 €), et les 5 jours du 1er au 5 juillet 2026 à 55 € par jour, soit 275 € (5 × 55 €), pour un total de 515 €.
- Attendu (RÉPONDU, sources : CG art. 4.4+Avenant art. 1) : 515 € au total : 6 jours du 25 au 30 juin à 40 €/jour (240 €) selon CG art. 4.4, puis 5 jours du 1er au 5 juillet à 55 €/jour (275 €) selon Avenant art. 1.

