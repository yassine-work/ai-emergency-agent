# Questions probables du jury et réponses (au moins 10 par membre)

> Tous les chiffres viennent de `results/` (graine 42) et du rapport. Ne jamais annoncer un chiffre qui n'y figure pas.
> En cas de doute, répondre « je vérifie dans le code », ouvrir le fichier et montrer.
> Équipe de 4 : répartition détaillée dans `docs/team.md`.

---

## E1 (Oussama LEJMI) : environnement (Bloc 1), orchestrateur (Bloc 6), interface, démonstration

**1. Pourquoi la disponibilité n'est-elle pas un attribut stocké ?**
Elle est *dérivée* : `is_available(r) = r.operational ∧ r non affectée`. La stocker créerait deux sources de vérité qui peuvent diverger, par exemple une ressource en panne encore marquée disponible. Les invariants de `HospitalState` (une ressource affectée au plus une fois, aucune affectation d'une ressource hors service) sont vérifiés à la construction.

**2. Comment gérez-vous la non-monotonie (une ressource tombe en panne) ?**
Les faits de perception sont *régénérés* à chaque cycle depuis l'état. Les faits ML/DL des patients concernés sont retirés (`retract_where`), puis la clôture est recalculée par chaînage avant. On ne fait pas de révision de croyances : on recalcule. C'est correct et suffisamment rapide à notre échelle (quelques dizaines de faits).

**3. Quand l'agent replanifie-t-il ?**
Dans trois cas seulement : (i) les besoins dérivés ont changé, (ii) une ressource a changé d'état, (iii) le validateur rejette le plan restant. Sinon, il poursuit son plan et l'écrit dans le journal. Dans le scénario 3, sur 5 mesures, il replanifie 2 fois et poursuit 3 fois.

**4. Et si une précondition devient fausse entre deux cycles ?**
`step()` vérifie les préconditions de chaque action sur l'état réel avant de l'exécuter. Une action invalide n'est jamais exécutée : l'agent l'écrit dans le journal et relance une délibération. Le test `test_execution_monitoring_blocks_invalid_action` provoque ce cas.

**5. Pourquoi des fonctions de transition pures ?**
`apply_event`, `assign`, `release` renvoient un nouvel état. Les tests sont déterministes, le planificateur peut simuler des actions sans effet de bord, et l'on peut comparer l'avant et l'après (le `ChangeSet` indique les patients et ressources touchés).

**6. Comment l'interface respecte-t-elle « convertir la saisie en représentation interne » ?**
Chaque formulaire Streamlit construit un objet du contrat (`PatientArrival`, `ResourceStatusChange`, `VitalsUpdate`) validé par pydantic. Une saisie invalide est refusée avec le message d'erreur. L'objet est passé à `agent.perceive()`, puis converti en faits par `state_to_facts`. Le test d'interface met ICU1 hors service via le formulaire et vérifie l'affichage de la replanification.

**7. Pourquoi des poids de priorité 1 / 10 / 100 / 1000 ?**
Pour qu'un besoin critique domine toute combinaison de besoins moins graves. Avec un rapport 3 (ablation), l'optimum laissait en moyenne 0,4 besoin critique non servi pour 8 patients. C'est contraire à l'objectif de l'énoncé.

**8. Pourquoi P2 n'a-t-il pas de médecin dans le scénario 2 ?**
Deux médecins, deux patients critiques, et notre modèle impose qu'une ressource ne serve qu'un patient à la fois. La priorité lexicographique sert d'abord les critiques. L'agent le *signale* comme violation au lieu de le cacher. Une perspective est de modéliser des ressources partagées.

**9. Quelle est la limite principale de votre modèle d'environnement ?**
Temps discret (une action vaut un pas), pas de durée de soin, pas de localisation. Ce choix garde l'espace d'états traitable par des méthodes exactes (UCS, A*, STRIPS).

**10. Que contient une `DecisionTrace` ?**
L'instant, le motif, les prédictions, les faits de base par origine, les faits dérivés avec règle et θ, les preuves par résolution des besoins USI, les besoins, l'allocation (statistiques, violations) et le plan. C'est la base du journal et de l'explicabilité.

**11. Si la démonstration plante ?**
Plan B en trois niveaux : la CLI en direct (2 à 3 s par scénario), puis les journaux enregistrés dans `results/scenarios/`, puis les slides 14 à 16 avec les chiffres réels.

---

## E2 (Wissem MEKKI) : logique (Bloc 2), planification (Bloc 5), scénarios, tests

**1. Expliquez l'unification et le test d'occurrence.**
Robinson : on parcourt les deux termes en appliquant la substitution courante, et on lie une variable au terme opposé si elle n'y apparaît pas. Sans le test d'occurrence, `x` et `f(x)` seraient unifiés en un terme infini, ce qui est incorrect. Exemple de l'énoncé : `RequiresSpecialist(x,Cardiology)` et `RequiresSpecialist(P1,Cardiology)` donnent `{x/P1}`.

**2. La résolution est-elle complète ?**
Elle est correcte. Pour des clauses de Horn cohérentes, la résolution avec *set-of-support*, où le support est la requête niée, est complète pour la réfutation. Comme la logique du premier ordre est seulement semi-décidable en général, nous imposons une limite de 2000 étapes : l'atteindre donne « inconnu », jamais « faux ». Un espace épuisé donne « non impliqué ».

**3. Pourquoi à la fois le chaînage avant et la résolution ?**
Le chaînage avant calcule *toute* la clôture une fois par cycle : c'est efficace pour extraire les besoins. La résolution justifie une conclusion *précise* (`RequiresICU(P1)?`) avec une preuve formelle. Un test vérifie que les deux sont d'accord.

**4. Comment traitez-vous les comparaisons numériques (SpO2 < 92) ?**
Par des prédicats intégrés évalués par attachement procédural dès que leurs arguments sont clos. En résolution, un littéral `¬GreaterEq(0.99,0.7)` vrai est supprimé ; une clause qui contient un littéral déjà vrai est écartée.

**5. Pourquoi la vérification de sûreté des règles ?**
Toute variable de la tête doit apparaître dans le corps (*range-restricted*). Le chaînage avant ne produit alors que des faits clos. Sans fonctions en tête, la clôture est finie et le calcul termine.

**6. Que veut dire « semi-naïf » ?**
À chaque itération, une règle ne se déclenche que si au moins une prémisse unifie avec un fait *nouveau* de l'itération précédente. Les mêmes dérivations ne sont pas refaites.

**7. Comment ML et DL entrent-ils dans la logique ?**
Comme faits `ML_Risk(P,classe,p)` et `DL_Risk(P,classe,p)`, exploités par des règles à seuil (L01 à L07). Par exemple `DL_Risk(x,Critical,p) ∧ GreaterEq(p,0.7) → CriticalRisk(x)`. Une prédiction incertaine (p < seuil) ne déclenche rien. Un test vérifie qu'en l'absence de preuve d'apprentissage, l'USI n'est pas allouée.

**8. Pourquoi une politique de dominance dans l'extraction des besoins ?**
Pour éviter les doubles besoins incohérents : l'USI domine le lit d'urgence, le moniteur est retiré si l'USI est requise, la salle d'examen n'est utilisée que si aucun lit n'est requis, et `RequiresSpecialist` précise `RequiresDoctor`.

**9. Pourquoi la logique de Horn et pas la logique du premier ordre complète ?**
L'inférence est efficace, la clôture est finie, et l'expressivité suffit pour des règles « si… alors… ». Le prix à payer : pas de disjonction en tête, pas de négation par l'échec. `NotUrgent` est calculé côté planification à partir de l'absence de `RequiresUrgentEvaluation`.

**10. Comment avez-vous testé ?**
111 tests pytest : contrats, environnement, unification (cas limites), chaînage avant, résolution (preuve, non-implication, extraction de réponse), ML, DL, recherche (optimalité, force brute, admissibilité), planification, agent (3 scénarios de bout en bout) et interface (Streamlit `AppTest`).

**11. Différence entre recherche et planification ?**
La recherche choisit *quelle configuration* (optimisation de coût, sans ordre). La planification trouve *quel ordre d'actions* l'atteint en respectant les préconditions. Les fusionner multiplierait les espaces (ordre × affectations).

**12. Votre planificateur est-il optimal ?**
A* avec h = ⌈buts restants / M⌉, où M est le nombre maximal de buts ajoutés par une action. h est admissible, donc le plan est de longueur minimale. À égalité de f, on préfère les nœuds profonds, puis les libérations, puis les patients prioritaires.

**13. Comment garantissez-vous qu'aucune action n'a de précondition fausse ?**
Le planificateur n'applique que des actions applicables. Un validateur indépendant rejoue chaque plan. À l'exécution, l'agent revérifie chaque action sur l'état réel. Un test vérifie que l'exécution réelle produit exactement les effets STRIPS.

**14. Pourquoi `ReserveICUBed` exige-t-il `CriticalRisk(p)` ?**
C'est l'exemple de l'énoncé. `CriticalRisk` est un fait dérivé par la KB et injecté dans l'état initial du planificateur : impossible de réserver l'USI sans justification logique. Un test le vérifie.

---

## E3 (Raef FAHEM) : Bloc 3 complet : données simulées, ML et DL

**1. Pourquoi des données simulées ?**
Aucun jeu public ne fournit à la fois instantanés, séries temporelles des mêmes patients et 4 classes de risque. MIMIC et eICU exigent une habilitation. Le générateur est reproductible (graine 42) et documenté (`docs/data.md`). Sa limite principale est la circularité, et nous la déclarons.

**2. Comment l'étiquette est-elle définie ?**
`s_T + 3·max(drift,0) + 0,08·[âge ≥ 65]`, découpé aux seuils 0,32 / 0,55 / 0,74. Il s'agit d'une sévérité projetée. On y ajoute 4 % de bruit vers une classe voisine.

**3. Pourquoi la forêt aléatoire ?**
Meilleur F1 macro en validation croisée (0,524 ± 0,014), le critère fixé avant de regarder le test. Le test donne 0,544 avant calibration et 0,560 après. Elle capture les interactions non linéaires (par exemple TA basse et douleur thoracique) sans normalisation.

**4. La régression logistique a un meilleur rappel Critical (0,615) : pourquoi ne pas la prendre ?**
Elle prédit beaucoup plus souvent Critical, au prix d'une exactitude de 0,587 contre 0,675. Dans notre architecture, le rappel critique est aussi assuré par le DL (0,872) et les règles (R13). Le ML n'est pas le seul garde-fou.

**5. Votre F1 de 0,56 est faible. Pourquoi ?**
Diagnostic oracle sur les variables cachées : sans la tendance, le plafond est de 0,636. Le reste du risque est invisible dans un instantané. Sur les patients qui se dégradent, le ML n'obtient que 0,344. Cela justifie le DL.

**6. Comment avez-vous sélectionné les variables ?**
Information mutuelle de chaque variable, comparée au maximum obtenu sur 30 permutations de l'étiquette. Les 2 variables bruit sont écartées (arrival_hour 0,0044 sous un seuil de 0,0191 ; weight_kg 0), ainsi que 3 symptômes peu informatifs. 13 variables sont gardées.

**7. Pourquoi calibrer, si cela baisse le rappel Critical (0,359 → 0,308) ?**
La KB compare la probabilité à des seuils (p ≥ 0,7). Sans calibration, ces seuils n'ont pas de sens. L'ECE passe de 0,080 à 0,026, et la log-loss et le score de Brier s'améliorent. Le compromis est assumé et rapporté.

**8. Surapprentissage ?**
Hyperparamètres choisis par validation croisée stratifiée en 5 plis, test utilisé une seule fois. L'écart CV/test est faible (0,524 contre 0,544), et la profondeur de la forêt est bornée.

**9. Comment gérez-vous le déséquilibre (6,5 % de Critical) ?**
Pondération des classes, F1 macro comme critère, rappel Critical suivi à part. Sans pondération, le rappel Critical tombe à 0,244.

**10. Votre prédiction pour P1 diffère de l'énoncé (High 0,87). Pourquoi ?**
L'énoncé donne un exemple illustratif. Notre modèle prédit réellement `ML_Risk(P1,Critical,0.89)`, et nous rapportons la valeur réelle. La règle de l'énoncé fondée sur `ML_Risk(…,High,…)` (L07) est bien déclenchée dans le scénario 3, à t1 (High 0,52).

**11. Pourquoi un réseau récurrent et pas un CNN ou un Transformer ?**
Les séquences sont courtes (3 à 8 mesures) et de longueur variable, et la dérive est lente et cumulative. Un RNN accumule un état. Un CNN 1D cherche des motifs locaux. Un Transformer est surdimensionné pour 8 pas et 4 800 séquences, avec un risque élevé de surapprentissage.

**12. GRU ou LSTM ?**
Sur 5 graines : GRU 0,765 ± 0,003 contre LSTM 0,755 ± 0,012. Le GRU est un peu meilleur, 4 fois plus stable, avec 20 % de paramètres en moins (5 028 contre 6 308). Avec la seule graine 42, le LSTM semblait meilleur : c'est pour cela que nous avons fait 5 graines. L'écart est faible ; le choix repose sur la stabilité.

**13. Comment gérez-vous les longueurs variables ?**
`pack_padded_sequence` : le remplissage n'influence pas l'état caché. À l'entraînement, troncature aléatoire entre 3 et 8 mesures (augmentation). Avec 4 mesures, F1 0,734.

**14. Comment évitez-vous le surapprentissage ?**
Petit modèle (32 unités), dropout 0,2, arrêt anticipé sur le F1 macro de validation (patience 12), restauration de la meilleure époque (18, arrêt à 30). Courbes d'apprentissage dans le rapport.

**15. Qu'apporte réellement le DL par rapport au ML ?**
F1 macro 0,763 contre 0,560 ; rappel Critical 0,872 contre 0,308 ; sur les patients qui se dégradent, 0,706 contre 0,344. Dans le scénario 3, le DL déclenche l'USI à t2, le ML seulement à t3.

**16. Ce gain n'est-il pas construit par le générateur ?**
En partie, oui : l'étiquette dépend de la tendance. C'est un choix assumé (le principe de la surveillance continue) et déclaré dans les limites. La référence « variables de tendance + régression logistique » (0,633) montre ce qu'une tendance calculée à la main apporte. Le GRU va au-delà.

**17. Qu'est-ce que le temperature scaling ?**
On divise les logits par T, ajusté sur la validation (T = 0,9). L'argmax ne change pas (F1 identique), mais les probabilités sont mieux calibrées : ECE 0,032 → 0,019.

**18. Que se passe-t-il pour un patient qui vient d'arriver ?**
En dessous de 2 mesures, `DLRiskPredictor` s'abstient : seul le ML fournit une preuve. C'est une complémentarité explicite.

**19. Pourquoi l'entropie croisée pondérée ?**
Les classes sont déséquilibrées : un poids inversement proportionnel à la fréquence empêche le réseau d'ignorer Critical.

---

## E4 (Yassine TRABELSI) : recherche (Bloc 4), expériences, slides

**1. Formulez votre problème de recherche.**
État (k, U) : k patients décidés, U ressources engagées. Initial (0, ∅) ; but k = n. Action : une option pour le patient k (ressource compatible, substitut dégradé ou non servi). Transition U ∪ ressources. Coût : les termes pondérés par la priorité.

**2. Prouvez l'admissibilité de votre heuristique.**
h(k,U) = somme, pour chaque patient restant, du coût minimal de ses options sur les ressources libres. Toute complétion réelle paie au moins ce minimum pour chaque patient, car elle respecte en plus les conflits. h relâche les conflits, donc ne surestime jamais. Cohérence : U grandit le long d'un chemin, donc les options diminuent et les minima croissent ; on a bien h(n) ≤ c(n,n') + h(n').

**3. A* est plus lent que UCS : à quoi sert-il ?**
A* développe en moyenne 31 % d'états en moins, mais calculer h demande d'énumérer les options de tous les patients restants à chaque nœud. C'est le compromis entre coût et qualité de l'heuristique. Sur des instances plus grandes ou plus contraintes, la réduction du nombre de nœuds finit par l'emporter. L'A* statique (en O(1)) montre l'autre extrême : peu informé, il ne développe presque pas moins d'états.

**4. Pourquoi le glouton n'est-il pas suffisant ?**
Avec des poids lexicographiques, il est optimal sur nos instances. Avec un rapport 3, il est sous-optimal sur 10 à 40 % des instances. A* garantit l'optimum quels que soient les poids.

**5. Pourquoi la couverture critique n'est-elle pas une contrainte dure ?**
Avec deux critiques et un lit USI, le problème deviendrait insoluble. La couverture passe par le coût, et les manques sont signalés comme violations.

**6. Qu'est-ce que la brisure de symétrie, et préserve-t-elle l'optimalité ?**
Parmi des ressources interchangeables, seul le premier membre libre est proposé. L'optimalité est préservée parce qu'elles ont le même coût. Exception : une ressource détenue forme sa propre classe, sinon on ne pourrait pas préférer la continuité des soins.

**7. Pourquoi le seuil 0,7 dans L01/L02 ?**
Il a été fixé a priori, puis sa sensibilité a été mesurée sur les 1 200 patients du test (`experiments/threshold_sensitivity.py`). À τ = 0,7, la décision USI a un rappel Critical de 0,808 et une précision de 0,851. À 0,5 : 0,885 et 0,734. À 0,9 : 0,487 et 0,927. Les règles seules ne détectent que 4 patients : la fusion est indispensable. Choisir τ sur le test serait une fuite d'information ; il faudrait le régler sur la validation ou le faire fixer par un expert.

**8. Comment avez-vous évalué vos algorithmes de recherche ?**
Sur des instances aléatoires (`random_instance`, rareté 0,7) de 3 à 10 patients, avec 10 graines par taille, soit 80 instances. Nous mesurons les états développés et générés, le temps, le coût, la couverture des besoins critiques et l'écart du glouton à l'optimum. UCS et A* trouvent le même coût sur 80/80 instances.

**9. À quoi sert l'A* statique ?**
C'est l'autre extrême du compromis : h précalculée une fois (minima avec toutes les ressources libres), lookup en O(1). Elle est admissible mais peu informée : elle ne développe presque pas moins d'états que UCS. Avec la version dynamique, elle montre que la qualité de h compte autant que son coût.

**10. Comment passer à l'échelle d'un hôpital entier ?**
L'espace d'états croît de façon exponentielle. Au-delà de quelques dizaines de patients : programmation linéaire en nombres entiers pour l'allocation, ou A* pondéré (f = g + w·h) avec une borne de sous-optimalité de w. Nos expériences s'arrêtent volontairement à 10 patients (quelques dizaines de millisecondes au plus).
