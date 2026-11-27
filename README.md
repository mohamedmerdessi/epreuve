# Assistant « Atlas Santé Essentielle » : réponses sourcées sur un contrat santé

Assistant qui répond en français aux questions sur le contrat **à partir des seules conditions générales (CG) et de l'avenant n° 1**. Chaque réponse donne la réponse, les sources au format « CG art. 4.4 » / « Avenant art. 1 » et un statut `RÉPONDU` ou `NON COUVERT PAR LES DOCUMENTS`. L'assistant applique le texte en vigueur à la date des soins et sait dire qu'il ne sait pas.

**En bref :** 20/20 réponses et 20/20 sources sur les 20 questions officielles, **stables sur 3 passages** ; 12/12 sur un jeu **inédit écrit après le gel du prompt** ; **0 garantie inventée** sur les 102 réponses des passages livrés. Tous les résultats livrés ont été produits par le code livré (empreinte en tête de chaque rapport).

## Démarrage rapide

Prérequis : Python 3.10 ou plus récent (testé avec 3.14) et une clé [OpenRouter](https://openrouter.ai/keys).

Depuis la racine du dépôt cloné :

```powershell
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS / Linux : cp .env.example .env
# puis renseigner OPENROUTER_API_KEY dans .env
```

**Lancement en une commande :**

```powershell
python bench.py          # 20 questions officielles → resultats.csv + rapport_banc.md (≈ 2 min)
```

Démo en direct (configuration mesurée par le banc) :

```powershell
python assistant.py "Combien est remboursée une chambre particulière en août 2026 ?"
python assistant.py               # mode interactif multi-tours (/reset, /quit)
```

`--fast` (raisonnement `low`, délai maximal 45 s) existe mais n'est pas recommandé pour la démo. Sur le banc, il n'a pas été plus rapide (médiane 20 s) et son p90 (47 s) dépasse son propre délai maximal.

Sans clé ni réseau, on peut tout de même vérifier le travail :

```powershell
python -m unittest discover -v    # 25 tests hors ligne (réseau coupé pendant les tests)
python bench.py --rescore         # renote les réponses enregistrées avec la notation actuelle
```

| Commande | Effet |
|---|---|
| `python bench.py --jeu regression` | jeu de régression ciblé (10 cas) → `runs/regression/` |
| `python bench.py --jeu inedit` | jeu inédit (12 cas, écrit après gel du prompt) → `runs/inedit/` |
| `python bench.py --fast` | même banc en mode démo → `runs/officiel_fast/` |
| `python bench.py --repetitions 3` | 3 passages et tableau de stabilité |
| `python mesure_garde_fou.py` | mesure du garde-fou seul sur 18 réponses dont 10 fausses |
| `python assistant.py --sans-garde-fou` / `--no-extraits` / `--help` | options de la démo |

## Fonctionnement

```mermaid
flowchart TD
    Q["Question du conseiller"] --> M["Modèle de chat · JSON strict<br/>date_soins, réponse, sources ∈ articles existants, statut"]
    D[("CG + avenant<br/>en entier dans le prompt")] --> M
    M --> C["Contrôles déterministes<br/>sources existantes · RÉPONDU sans source → NON COUVERT<br/>soins avant 2026 → NON COUVERT · alertes de date"]
    C --> G{"Garde-fou<br/>(modèle de décision)"}
    G -- "p ≥ 0,5" --> OK["Réponse + sources + extrait de chaque article"]
    G -- "p < 0,5" --> B["Bloquée : NON COUVERT,<br/>texte brut conservé pour audit"]
    G -- "indisponible" --> W["Réponse affichée,<br/>signalée « non vérifiée »"]
```

Choix et raisons :

- **Pas de RAG.** Les deux documents font moins de 85 lignes. Les passer en entier supprime le risque de rater le bon passage à la recherche, et l'avenant reste toujours visible à côté des articles 4.4 et 5.2 qu'il modifie.
- **Sortie contrainte.** `json_schema` strict : le statut ne peut prendre que deux valeurs et les sources sont une **énumération fermée des 40 références qui existent** (articles, sous-articles, préambules). Le modèle ne peut pas citer un article inventé. `provider.require_parameters` écarte les fournisseurs qui ignoreraient le schéma.
- **Échec fermé sur le cœur.** Statut invalide, `RÉPONDU` sans source valide ou soins antérieurs au 1er janvier 2026 deviennent `NON COUVERT`. Une panne d'API s'affiche comme *erreur technique*, jamais comme un refus. Le banc s'interrompt alors, pour qu'une panne ne gonfle pas le taux de refus justes.
- **Garde-fou.** Un second modèle, non génératif (`google/gemini-decision-1`), juge si la réponse et ses sources sont fondées sur les documents. Sa question est générique et ne contient aucune réponse du banc. Sous 0,5, la réponse est bloquée. S'il ne répond pas, la réponse reste affichée mais **signalée « non vérifiée »**. Le bloquer dans ce cas ferait tout refuser à la moindre panne de cette API alpha.
- **Démo robuste.** Délai maximal par question, nouvelles tentatives comprises : 90 s, 45 s en `--fast`, 180 s pour le banc. Une sortie tronquée est relancée une fois avec un plafond de jetons plus haut, plutôt que d'afficher une erreur. Le mode multi-tours garde la date de soins des tours précédents. UTF-8 forcé sous Windows.

Modèles (modifiables dans `.env`) : `google/gemini-4-carbon` pour la réponse, avec un raisonnement obligatoire (`medium` par défaut, `low` en `--fast`), et `google/gemini-decision-1` pour le garde-fou. Tous deux passent par OpenRouter.

## Banc d'évaluation

Trois jeux de questions, de crédibilité différente, sont présentés comme tels :

| Jeu | Taille | Rôle | Limite |
|---|---|---|---|
| **Officiel** (`questions_evaluation.csv`) | 20 | les questions de l'épreuve ; réponses attendues rédigées à la main et vérifiées article par article | le prompt a été ajusté après lecture des erreurs du premier passage : la mesure est optimiste |
| **Régression ciblée** (`questions_regression.csv`) | 10 | cas pièges : préambules, décembre 2025, accident avant prise d'effet, séjour à cheval sur le 1er juillet, imputation S1/S2, « 100 % santé », injection de prompt | **rédigé dans la même session que les règles du prompt qui les traitent** : c'est un test de non-régression, pas une mesure de généralisation |

Pour chaque question, `reponses_*.csv` définit le statut attendu, les sources requises (`|` pour une alternative, `+` pour plusieurs requises), les sources acceptées en plus, les éléments clés (expressions régulières) et des **motifs interdits** (plafond dépassé, mauvais tarif d'avenant…). `bench.py` calcule :

- **réponses exactes** : bon statut, tous les éléments clés et aucun motif interdit ;
- **sources exactes** : sources requises présentes et aucune source hors liste ;
- **refus justes** (questions hors documents refusées) et **refus à tort** ;
- **garanties inventées**, l'erreur la plus grave : `RÉPONDU` sur une question hors documents, « oui » sur une question dont la réponse est non, ou motif interdit présent ;
- un **intervalle de confiance à 95 % (Wilson)**, la latence (médiane, p90, max) et le coût.

Chaque passage enregistre son horodatage, le modèle et le fournisseur réellement servis, les jetons, le coût et l'empreinte sha256 de `assistant.py` et du prompt. On peut ainsi vérifier que les résultats livrés viennent bien du code livré. `test_bench.py` vérifie aussi la notation elle-même : les 20 réponses attendues doivent passer, 19 réponses volontairement fausses (polarité inversée, plafond dépassé, mauvais tarif d'avenant, refus à tort) doivent échouer, et 3 variantes de mise en forme doivent passer.

**Sources acceptées.** Pour quelques questions, une source supplémentaire pertinente est acceptée sans être exigée : CG art. 4.4 à côté de l'Avenant art. 1, CG art. 3 quand l'ancienneté est donnée, CG art. 7.2 pour expliquer la fausse prémisse de Q12. Certaines de ces acceptations ont été ajoutées après lecture des sorties du premier passage. Elles ne valident jamais une réponse fausse, mais elles rendent le taux de sources exactes un peu plus indulgent.

## Résultats

Tous les passages ci-dessous ont été produits par le même `assistant.py`, dont l'empreinte (sha256) figure en tête de chaque rapport. Raisonnement `medium` sauf mention contraire.

| Indicateur | Officiel (20 q.) | Officiel `--fast` | Régression (10 cas) | **Inédit (12 q.)** |
|---|---|---|---|---|
| Réponses exactes | **20/20** (3 passages sur 3) | 20/20 | 10/10 | **12/12** |
| Sources exactes | **20/20** (3 passages sur 3) | 20/20 | 9/10 | **12/12** |
| Refus justes | 2/2 | 2/2 | 2/2 | 2/2 |
| Refus à tort | 0 | 0 | 0 | 0 |
| **Garanties inventées** | **0** | **0** | **0** | **0** |
| IC 95 % des réponses exactes (Wilson) | 84–100 % | 84–100 % | 72–100 % | 76–100 % |
| Latence médiane / max | 20 s / 27 s | 20 s / 51 s | 20 s / 61 s | 18 s / 30 s |
| Coût (modèle de réponse) | 0,21 $ par passage | 0,18 $ | 0,13 $ | 0,15 $ |

- Rapports détaillés : [`rapport_banc.md`](rapport_banc.md) (officiel, avec le tableau de stabilité), [`runs/officiel_fast/`](runs/officiel_fast/rapport_banc.md), [`runs/regression/`](runs/regression/rapport_banc.md), [`runs/inedit/`](runs/inedit/rapport_banc.md).
- **Garde-fou :** aucune bonne réponse bloquée à tort sur 54 jugées. Sur les réponses construites de `mesure_garde_fou.py` ([sortie](runs/mesure_garde_fou.txt)) : **18 verdicts justes sur 18**, dont 10/10 réponses fausses signalées (p ≤ 0,14). Les 18 cas comprennent 4 vraies réponses (abrégées) et leurs 4 mutations (montant, âge, durée ou polarité altérés). 17 des 18 cas portent sur des questions du jeu officiel ou de régression : ce n'est pas une mesure indépendante.
- **Historique :** [`runs/v1/`](runs/v1/rapport_banc.md) garde le premier passage (20/20 réponses, 14/20 sources). [`runs/inedit_premier_passage/`](runs/inedit_premier_passage/rapport_banc.md) garde le passage du jeu inédit fait avant la correction du délai maximal décrite ci-dessous (même prompt, 12/12).

## Analyse des erreurs

**Passage livré : une seule erreur, une source en trop (régression R4).** Pour le séjour à cheval sur le 1er juillet, la réponse est juste (515 €), mais l'assistant cite aussi « Avenant préambule », où figure la date d'application. La citation se défend. Elle n'a pas été ajoutée aux sources acceptées après coup : modifier la grille après avoir vu la sortie, c'est ce qui rend un banc complaisant.

**Ce que le banc a révélé côté robustesse : le délai maximal ne tenait pas.** Une question du jeu de régression (R5, imputation S1/S2) a pris 117 s, alors que la limite était de 90 s. La raison : OpenRouter envoie des espaces de maintien de connexion pendant que le modèle réfléchit, ce qui réarme sans cesse le délai de lecture de `requests`. Le délai est désormais imposé par un fil d'exécution séparé (`_call_with_hard_timeout`, testé hors ligne). Ensuite, tous les jeux ont été rejoués sur le code corrigé. Le banc utilise un délai de 180 s, la démo 90 s.

**La latence dépend surtout du fournisseur.** Le jeu inédit a donné une médiane de 11,6 s au premier passage et de 17,9 s au second, avec le même prompt et le même nombre médian de jetons générés (383 contre 382). Le mode `--fast` (raisonnement `low`, le minimum accepté par ce modèle) n'apporte pas de gain fiable. C'est l'écart que la partie B traite avec un modèle sans raisonnement long, à condition qu'il refasse 0 garantie inventée sur les trois jeux.

**Premier passage du banc : 6 écarts de sources sur 20, aucune erreur de fond.** Le modèle ajoutait des citations non demandées : le délai de carence CG art. 3 sur des questions de tarif, CG art. 1 en contexte général. Le prompt a ensuite été resserré sur les citations. C'est de l'ajustement sur le jeu officiel, d'où le jeu inédit.

**Ce que j'en conclus :**

- **Le chiffre honnête est celui du jeu inédit**, pas le 100 % du jeu officiel, sur lequel le prompt a été réglé. Avec 20 questions, même 20/20 ne garantit qu'un taux d'exactitude supérieur à 84 % (borne basse de Wilson).
- **Un arbitrage assumé : la prudence sur les carences.** Sans ancienneté de contrat dans la question, l'assistant donne le tarif sans rappeler les délais de carence (règle 7 du prompt). C'est plus lisible pour le conseiller et cela supprimait les citations parasites de CG art. 3. Mais un conseiller pressé pourrait oublier de vérifier l'ancienneté. En production, il faudrait afficher la carence comme une information de contexte, sans la mélanger à la réponse.
- **Le prompt contient des règles par cas** (« 100 % santé », soins de 2025, séjour à cheval sur le 1er juillet). Elles corrigent des erreurs réelles mais généralisent mal. L'évolution suivante consisterait à remplacer la gestion des dates par du code : construire le texte consolidé en vigueur à la date des soins (CG, avec 4.4 et 5.2 remplacés après le 1er juillet 2026) et ne donner au modèle que ce texte.
- **La notation par expressions régulières a ses limites.** Un montant inventé qui ne figure pas dans les motifs interdits passerait. Une relecture humaine des réponses reste indispensable : chaque rapport donne la réponse complète de chaque question en erreur, et `resultats_detailles.json` donne toutes les autres.
- **Le garde-fou n'a jamais rencontré de vraie mauvaise réponse sur le banc.** Sa capacité de détection n'est mesurée que sur 18 cas construits (`mesure_garde_fou.py`), dont 6 reprennent des questions du jeu officiel. Il faudra des appels réels annotés pour calibrer un seuil de production (0,80 visé dans la note de la partie B).

## Limites connues

- **Termes non définis par les documents.** « Adulte » en CG art. 6.1 ne dit rien des 16-17 ans. « Échéance annuelle » (CG art. 11.1) n'est pas datée. CG art. 5.1 cite l'OPTAM mais pas l'OPTAM-CO, alors que l'article 4.2 cite les deux. La règle « n'étends jamais une garantie à un cas que l'article ne nomme pas » demande de signaler la limite, sans garantie que le modèle le fasse toujours.
- **Q3 (appendicite)** suppose qu'une appendicite est une maladie et non un accident : c'est la seule connaissance extérieure utilisée, et la réponse attendue le dit.
- **Latence.** Le modèle impose un raisonnement : 10 à 30 s par question en général, loin du budget de 2,3 s de la partie B. La note explique comment combler l'écart. Une question ambiguë peut faire déborder le raisonnement au-delà de 2 048 jetons. La sortie est alors tronquée et relancée avec un plafond plus haut, ce qui double le temps. Dans ce cas, la démo atteint son délai de 90 s et affiche *erreur technique*, jamais une réponse non vérifiée.

## Partie B : note d'architecture du copilote

- PDF d'une page A4 : [`partie_b/note_architecture.pdf`](partie_b/note_architecture.pdf)
- Source reproductible : [`partie_b/note_architecture.html`](partie_b/note_architecture.html). Pour l'imprimer en PDF avec Chrome ou Edge : `chrome --headless --no-pdf-header-footer --print-to-pdf=note_architecture.pdf note_architecture.html`.

## Structure du dépôt

```
assistant.py              assistant (CLI + fonction answer)
bench.py                  banc d'évaluation (3 jeux, rescore, répétitions)
mesure_garde_fou.py       mesure du garde-fou seul
test_assistant.py         tests hors ligne de l'assistant
test_bench.py             tests hors ligne de la notation
CG_…md, Avenant_…md       documents contractuels fournis
questions_*.csv           questions (officiel, regression, inedit)
reponses_*.csv            réponses attendues rédigées
resultats.csv             livrable : id ; réponse ; sources ; statut (20 questions)
rapport_banc.md           résultat du banc sur le jeu officiel
resultats_detailles.json  réponses complètes + métadonnées du passage
runs/                     autres passages : v1 (premier passage du banc), officiel_passages (3 répétitions), officiel_fast, regression, inedit, mesure du garde-fou
partie_b/                 note d'architecture (HTML + PDF)
```

`resultats.csv` est en UTF-8 sans BOM, séparateur `;`, sources séparées par des virgules. Pour l'ouvrir dans Excel : *Données → À partir d'un fichier texte/CSV → UTF-8*.

## Outils d'IA utilisés et part personnelle

- **Assistants d'IA utilisés : Claude Code et Antigravity.**
  - Aide à la rédaction et à la refactorisation du code Python (`assistant.py`, `bench.py`, `test_assistant.py`, `test_bench.py`, `mesure_garde_fou.py`).
  - Revue critique des cas limites et mise en page HTML/CSS de la note de la partie B.
- **Mes choix d'architecture et de méthode :**
  - approche sans RAG (injection complète des deux textes, sortie JSON contrainte) et double contrôle : règles déterministes sur les sources et les dates, garde-fou séparé ;
  - règles métier : « Sécurité sociale incluse », refus sur le panier « 100 % santé » absent des textes, distinction entre prise d'effet (CG art. 2.2) et carence, imputation S1/S2 (Avenant art. 2) ;
  - protocole d'évaluation : grille des réponses attendues, motifs interdits, garanties inventées comptées à part, jeux de questions séparés ;
  - architecture du copilote de la partie B : capture SIPREC en écoute seule, ASR hébergé HDS en UE, affichage en deux temps, essai randomisé en groupes parallèles.
- **Ce que j'ai vérifié moi-même :**
  - relecture ligne à ligne des réponses attendues face aux articles des CG et de l'avenant ;
  - relecture des sorties de l'assistant sur chaque passage du banc ;
  - exécution des tests hors ligne et du banc ;
  - contrôle visuel de la note PDF (1 page A4) ;
  - exclusion de `.env` et du sujet `.docx` par `.gitignore` : aucune clé d'API dans le dépôt.
