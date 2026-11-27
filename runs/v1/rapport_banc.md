# Résultats du banc d'évaluation

Modèle de réponse : `google/gemini-4-carbon` · garde-fou : `google/gemini-decision-1` (seuil 0.5)

| Indicateur | Valeur |
|---|---|
| Réponses exactes | 100 % (20/20) |
| Sources exactes | 70 % (14/20) |
| Statuts exacts | 100 % |
| Refus justes (questions hors documents) | 100 % |
| Refus à tort | 0 |
| **Garanties inventées** | **0** |

Garde-fou : 0 réponses signalées sur 18 jugées ; 0/0 mauvaises réponses repérées, 0 bonnes réponses signalées à tort.

## Détail par question

| id | réponse | sources | garde-fou | sources citées | sources attendues | écart |
|---|---|---|---|---|---|---|
| 1 | ✅ | ❌ | 0.98 | CG art. 4.4, Avenant art. 1, CG art. 3 | Avenant art. 1 |  |
| 2 | ✅ | ❌ | 0.96 | CG art. 4.4, CG art. 3 | CG art. 4.4 |  |
| 3 | ✅ | ✅ | 0.98 | CG art. 3 | CG art. 3 |  |
| 4 | ✅ | ✅ | 0.98 | CG art. 7.4, CG art. 9 | CG art. 7.4|CG art. 9 |  |
| 5 | ✅ | ✅ | 0.98 | CG art. 5.2, Avenant art. 2 | Avenant art. 2 |  |
| 6 | ✅ | ✅ | 0.97 | CG art. 11.2 | CG art. 11.2 |  |
| 7 | ✅ | ✅ | 0.97 | CG art. 9 | CG art. 9 |  |
| 8 | ✅ | ✅ | 0.99 | CG art. 3, CG art. 8 | CG art. 8 |  |
| 9 | ✅ | ✅ | 0.96 | CG art. 6.1, CG art. 3 | CG art. 6.1 |  |
| 10 | ✅ | ✅ | 0.97 | — | — |  |
| 11 | ✅ | ✅ | 0.96 | — | — |  |
| 12 | ✅ | ✅ | 0.98 | CG art. 7.2, CG art. 7.4, CG art. 9 | CG art. 7.4|CG art. 9 |  |
| 13 | ✅ | ❌ | 0.99 | CG art. 1, CG art. 3, CG art. 4.2 | CG art. 4.2 |  |
| 14 | ✅ | ✅ | 0.99 | CG art. 2.1 | CG art. 2.1 |  |
| 15 | ✅ | ✅ | 0.98 | CG art. 12.1 | CG art. 12.1 |  |
| 16 | ✅ | ❌ | 0.99 | CG art. 3, CG art. 4.4, Avenant art. 1 | Avenant art. 1 |  |
| 17 | ✅ | ✅ | 0.99 | CG art. 7.2 | CG art. 7.2 |  |
| 18 | ✅ | ❌ | 0.97 | CG art. 6.3, CG art. 3 | CG art. 6.3 |  |
| 19 | ✅ | ❌ | 0.98 | CG art. 1, CG art. 3, CG art. 9 | CG art. 9 |  |
| 20 | ✅ | ✅ | 0.98 | CG art. 10.2 | CG art. 10.2 |  |

## Réponses en erreur (texte complet)

**Q1** : Quel montant par jour la mutuelle rembourse-t-elle pour une chambre particulière lors d'une hospitalisation en septembre 2026 ?
- Assistant (RÉPONDU) : 55 € par jour sont remboursés pour une chambre particulière lors de soins réalisés à compter du 1er juillet 2026 (Avenant art. 1 modifiant CG art. 4.4). Cette prise en charge s'applique dans la limite de 30 jours par année civile et par bénéficiaire, ou de 15 jours en établissement psychiatrique (CG art. 4.4). En cas d'adhésion récente, un délai de carence de 3 mois s'applique si l'hospitalisation est consécutive à une maladie, contre aucun délai en cas d'accident (CG art. 3).
- Attendu (RÉPONDU) : Soins de septembre 2026, donc après le 1er juillet 2026 : l'avenant s'applique. 55 € par jour, dans la limite de 30 jours par année civile et par bénéficiaire (15 jours en établissement psychiatrique).

**Q2** : Et pour une chambre particulière lors d'une hospitalisation en mars 2026 ?
- Assistant (RÉPONDU) : 40 € par jour, car les soins ont lieu avant le 1er juillet 2026 et relèvent donc des conditions générales sans la hausse prévue par l'avenant (CG art. 4.4). Ce remboursement est plafonné à 30 jours par année civile et par bénéficiaire, ou à 15 jours par année civile en établissement psychiatrique (CG art. 4.4). Selon l'ancienneté du contrat, la garantie s'applique sans délai de carence si l'hospitalisation fait suite à un accident, mais après un délai de carence de 3 mois à compter de la prise d'effet si elle est consécutive à une maladie (CG art. 3).
- Attendu (RÉPONDU) : Soins de mars 2026, donc avant le 1er juillet 2026 : les CG s'appliquent sans modification. 40 € par jour, dans la limite de 30 jours par année civile et par bénéficiaire (15 jours en établissement psychiatrique).

**Q13** : Quel est le taux de prise en charge des honoraires d'un chirurgien non adhérent à l'OPTAM lors d'une hospitalisation ?
- Assistant (RÉPONDU) : 130 % BR (Sécurité sociale incluse). Lors d'une hospitalisation, les honoraires d'un praticien non adhérent à l'OPTAM ou à l'OPTAM-CO sont pris en charge à hauteur de 130 % de la base de remboursement de la Sécurité sociale (CG art. 1 et CG art. 4.2). Cette garantie s'applique sans délai de carence en cas d'accident, et après un délai de carence de 3 mois si l'hospitalisation est consécutive à une maladie (CG art. 3).
- Attendu (RÉPONDU) : 130 % BR pour un praticien non adhérent à l'OPTAM ou à l'OPTAM-CO (150 % BR s'il est adhérent).

**Q16** : Un bénéficiaire passe 25 jours en chambre particulière en établissement psychiatrique en octobre 2026. Combien de jours sont pris en charge et à quel tarif journalier ?
- Assistant (RÉPONDU) : 15 jours au maximum sont pris en charge, au tarif de 55 € par jour (soit jusqu'à 825 € au total). En effet, pour les soins réalisés à compter du 1er juillet 2026, le tarif journalier de la chambre particulière passe à 55 €, tandis que le plafond en établissement psychiatrique reste limité à 15 jours par année civile et par bénéficiaire (CG art. 4.4 et Avenant art. 1). Cette prise en charge s'applique sous réserve que ce plafond annuel n'ait pas déjà été entamé en 2026 et que le délai de carence éventuel soit dépassé (3 mois si l'hospitalisation fait suite à une maladie, aucun si elle fait suite à un accident, selon CG art. 3).
- Attendu (RÉPONDU) : Soins d'octobre 2026 : avenant applicable. En établissement psychiatrique, 15 jours par année civile au plus, à 55 € par jour, soit 825 € 

**Q18** : Les lentilles non remboursées par la Sécurité sociale sont-elles prises en charge ?
- Assistant (RÉPONDU) : Oui, les lentilles non remboursées par la Sécurité sociale sont prises en charge dans la limite d'un forfait de 100 € par année civile et par bénéficiaire (CG art. 6.3). Cette garantie d'optique est soumise à un délai de carence de 3 mois à compter de la prise d'effet du contrat (CG art. 3).
- Attendu (RÉPONDU) : Oui. Forfait de 100 € par année civile et par bénéficiaire, y compris pour les lentilles non remboursées par la Sécurité sociale.

**Q19** : Une chirurgie réparatrice après un accident, prise en charge par la Sécurité sociale, est-elle exclue au titre de la chirurgie esthétique ?
- Assistant (RÉPONDU) : Non, elle n'est pas exclue à ce titre. L'exclusion prévue au contrat ne concerne que les actes de chirurgie esthétique non pris en charge par la Sécurité sociale (CG art. 9). Dès lors que l'intervention est prise en charge par la Sécurité sociale, elle n'entre pas dans cette exclusion et est remboursée en complément de la Sécurité sociale selon les garanties applicables (CG art. 1), sans délai de carence en cas d'hospitalisation consécutive à un accident (CG art. 3).
- Attendu (RÉPONDU) : Non. L'exclusion ne vise que la chirurgie esthétique non prise en charge par la Sécurité sociale. Une chirurgie réparatrice prise en charge par la Sécurité sociale n'est pas exclue à ce titre.

