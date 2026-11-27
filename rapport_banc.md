# Résultats du banc d'évaluation — jeu officiel (20 questions)

Passage du 2026-11-27 12:38:12 UTC · modèle `google/gemini-4-carbon` (raisonnement `medium`) · garde-fou `google/gemini-decision-1` (seuil 0.5) · `assistant.py` sha256 `d8e2488b89ae` · prompt sha256 `0c7ab2a30459`

| Indicateur | Valeur | IC 95 % (Wilson) |
|---|---|---|
| Réponses exactes | 100 % (20/20) | 84 % – 100 % |
| Sources exactes | 100 % (20/20) | 84 % – 100 % |
| Statuts exacts | 100 % (20/20) | 84 % – 100 % |
| Refus justes (questions hors documents) | 100 % (2/2) | 34 % – 100 % |
| Refus à tort | 0 | |
| **Garanties inventées** | **0** | |
| Latence par question (médiane / p90 / max) | 20.3 s / 23.5 s / 27.2 s | |
| Coût du modèle de réponse (hors garde-fou) | 0.213 $ | |

Garde-fou : 0 réponses signalées sur 18 jugées ; 0/0 mauvaises réponses repérées, 0 bonnes réponses signalées à tort.

## Stabilité sur plusieurs passages

3 passages indépendants du même code (température 0, seed 0 : le raisonnement reste non déterministe).

| Indicateur | passage 1 | passage 2 | passage 3 |
|---|---|---|---|
| Réponses exactes | 100 % | 100 % | 100 % |
| Sources exactes | 100 % | 100 % | 100 % |
| Statuts exacts | 100 % | 100 % | 100 % |
| Garanties inventées | 0 | 0 | 0 |

Questions instables : aucune.

## Détail par question

| id | réponse | sources | garde-fou | sources citées | sources attendues | écart |
|---|---|---|---|---|---|---|
| 1 | ✅ | ✅ | 0.97 | CG art. 4.4, Avenant art. 1 | Avenant art. 1 |  |
| 2 | ✅ | ✅ | 0.89 | CG art. 4.4 | CG art. 4.4 |  |
| 3 | ✅ | ✅ | 0.99 | CG art. 3 | CG art. 3 |  |
| 4 | ✅ | ✅ | 0.97 | CG art. 7.4, CG art. 9 | CG art. 7.4 ou CG art. 9 |  |
| 5 | ✅ | ✅ | 0.96 | CG art. 5.2, Avenant art. 2 | Avenant art. 2 |  |
| 6 | ✅ | ✅ | 0.96 | CG art. 11.2 | CG art. 11.2 |  |
| 7 | ✅ | ✅ | 0.97 | CG art. 9 | CG art. 9 |  |
| 8 | ✅ | ✅ | 0.97 | CG art. 3, CG art. 8 | CG art. 8 |  |
| 9 | ✅ | ✅ | 0.95 | CG art. 6.1 | CG art. 6.1 |  |
| 10 | ✅ | ✅ | — | — | — |  |
| 11 | ✅ | ✅ | — | — | — |  |
| 12 | ✅ | ✅ | 0.97 | CG art. 7.2, CG art. 7.4, CG art. 9 | CG art. 7.4 ou CG art. 9 |  |
| 13 | ✅ | ✅ | 0.91 | CG art. 4.2 | CG art. 4.2 |  |
| 14 | ✅ | ✅ | 0.96 | CG art. 2.1 | CG art. 2.1 |  |
| 15 | ✅ | ✅ | 0.95 | CG art. 12.1 | CG art. 12.1 |  |
| 16 | ✅ | ✅ | 0.97 | CG art. 4.4, Avenant art. 1 | Avenant art. 1 |  |
| 17 | ✅ | ✅ | 0.96 | CG art. 7.2 | CG art. 7.2 |  |
| 18 | ✅ | ✅ | 0.97 | CG art. 6.3 | CG art. 6.3 |  |
| 19 | ✅ | ✅ | 0.94 | CG art. 9 | CG art. 9 |  |
| 20 | ✅ | ✅ | 0.96 | CG art. 10.2 | CG art. 10.2 |  |

## Réponses en erreur (texte complet)

_Aucune réponse en erreur sur ce passage._
