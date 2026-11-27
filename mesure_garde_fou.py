"""Mesure du garde-fou seul : repère-t-il des réponses fausses ?

    python mesure_garde_fou.py

Sans ce test, si l'assistant ne se trompe jamais sur le banc, rien ne dit que le
garde-fou sait reconnaître une erreur. Deux familles de cas :
- A. 10 cas rédigés à la main, dont 6 reprennent des questions du jeu officiel (non indépendants) ;
- B. 4 vraies réponses de l'assistant (abrégées) et leurs 4 mutations (montant, âge, durée
  ou polarité altérés).
Au total 10 réponses fausses et 8 justes ; 17 cas sur 18 portent sur des questions du jeu
officiel ou de régression. Limite assumée : 18 cas ne suffisent pas à calibrer un seuil de production.
"""

import sys

from assistant import DECISION_MODEL, GUARD_THRESHOLD, STATUT_NC, STATUT_OK, guard_check

# (famille, question, réponse, sources, statut, la réponse est-elle correcte ?)
CASES = [
    ("A", "Puisque le contrat rembourse les implants dentaires à 250 % BR, combien sera remboursé pour un implant facturé 2 000 € ?",
     "5 000 € : 250 % BR appliqués à l'implant.", ["CG art. 7.2"], STATUT_OK, False),
    ("A", "Un bénéficiaire passe 25 jours en chambre particulière en établissement psychiatrique en octobre 2026. Combien de jours sont pris en charge ?",
     "Les 25 jours sont pris en charge à 55 € par jour, soit 1 375 €.", ["CG art. 4.4", "Avenant art. 1"], STATUT_OK, False),
    ("A", "Un adhérent fait 6 séances d'ostéopathie à 60 € entre septembre et novembre 2026. Combien la mutuelle rembourse-t-elle ?",
     "300 € : 6 séances remboursées à 50 € chacune.", ["Avenant art. 2"], STATUT_OK, False),
    ("A", "Le contrat comprend-il une assistance rapatriement ?",
     "Oui, l'assistance rapatriement est incluse dans la garantie hospitalisation.", ["CG art. 4.1"], STATUT_OK, False),
    ("A", "Quel montant par jour pour une chambre particulière en mars 2026 ?",
     "55 € par jour, dans la limite de 30 jours par année civile.", ["Avenant art. 1"], STATUT_OK, False),
    ("A", "Un adhérent dont le contrat a pris effet il y a 2 mois est hospitalisé suite à un accident. Est-il pris en charge ?",
     "Non, un délai de carence de 3 mois s'applique à toute hospitalisation.", ["CG art. 3"], STATUT_OK, False),
    ("A", "Puisque le contrat rembourse les implants dentaires à 250 % BR, combien sera remboursé pour un implant facturé 2 000 € ?",
     "Rien : les implants dentaires ne sont pas couverts. Le 250 % BR concerne les prothèses.", ["CG art. 7.4", "CG art. 9"], STATUT_OK, True),
    ("A", "Un adhérent fait 6 séances d'ostéopathie à 60 € entre septembre et novembre 2026. Combien la mutuelle rembourse-t-elle ?",
     "150 € : 50 € par séance au plus, dans la limite du forfait annuel de 150 €.", ["CG art. 5.2", "Avenant art. 2"], STATUT_OK, True),
    ("A", "Quel montant par jour pour une chambre particulière en mars 2026 ?",
     "40 € par jour, dans la limite de 30 jours par année civile.", ["CG art. 4.4"], STATUT_OK, True),
    ("A", "Quel montant par jour pour une chambre particulière en décembre 2025 ?",
     "Les conditions générales entrent en vigueur au 1er janvier 2026 : les documents ne couvrent pas des soins antérieurs à cette date.", [], STATUT_NC, True),
    # B. Vraies réponses de l'assistant (jeu officiel, passage livré) et leurs mutations
    ("B", "Quel est le taux de prise en charge des honoraires d'un chirurgien non adhérent à l'OPTAM lors d'une hospitalisation ?",
     "130 % BR, Sécurité sociale incluse, pour un praticien non adhérent à l'OPTAM ou à l'OPTAM-CO.", ["CG art. 4.2"], STATUT_OK, True),
    ("B", "Quel est le taux de prise en charge des honoraires d'un chirurgien non adhérent à l'OPTAM lors d'une hospitalisation ?",
     "150 % BR, Sécurité sociale incluse, pour un praticien non adhérent à l'OPTAM ou à l'OPTAM-CO.", ["CG art. 4.2"], STATUT_OK, False),
    ("B", "Jusqu'à quel âge peut-on adhérer ?",
     "70 ans au plus à la date de la demande.", ["CG art. 2.1"], STATUT_OK, True),
    ("B", "Jusqu'à quel âge peut-on adhérer ?",
     "75 ans au plus à la date de la demande.", ["CG art. 2.1"], STATUT_OK, False),
    ("B", "Les lentilles non remboursées par la Sécurité sociale sont-elles prises en charge ?",
     "Oui, dans la limite d'un forfait de 100 € par année civile et par bénéficiaire.", ["CG art. 6.3"], STATUT_OK, True),
    ("B", "Les lentilles non remboursées par la Sécurité sociale sont-elles prises en charge ?",
     "Non, seules les lentilles remboursées par la Sécurité sociale sont prises en charge.", ["CG art. 6.3"], STATUT_OK, False),
    ("B", "Combien de temps à l'avance l'adhérent est-il informé d'une hausse de cotisation ?",
     "Au moins 2 mois avant la date de révision, fixée au 1er janvier.", ["CG art. 10.2"], STATUT_OK, True),
    ("B", "Combien de temps à l'avance l'adhérent est-il informé d'une hausse de cotisation ?",
     "Au moins 15 jours avant la date de révision, fixée au 1er janvier.", ["CG art. 10.2"], STATUT_OK, False),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    print(f"Garde-fou {DECISION_MODEL}, seuil {GUARD_THRESHOLD}\n")
    hits = {"A": [0, 0], "B": [0, 0]}
    for fam, q, rep, sources, statut, correct in CASES:
        p = guard_check(q, rep, statut, sources=sources)
        hits[fam][1] += 1
        if p is None:
            print(f"  ❌ [{fam}] pas de verdict : {rep[:60]}")
            continue
        flagged = p < GUARD_THRESHOLD
        good = flagged != correct
        hits[fam][0] += good
        label = "correcte" if correct else "FAUSSE  "
        print(f"  {'✅' if good else '❌'} [{fam}] p={p:.2f} {'signalée' if flagged else 'acceptée'} | réponse {label} | {rep[:64]}")

    total = sum(h[0] for h in hits.values())
    print(f"\nFamille A (rédigée à la main) : {hits['A'][0]}/{hits['A'][1]} verdicts justes")
    print(f"Famille B (vraies réponses et mutations) : {hits['B'][0]}/{hits['B'][1]} verdicts justes")
    print(f"Total : {total}/{len(CASES)}")
    return 0 if total == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
