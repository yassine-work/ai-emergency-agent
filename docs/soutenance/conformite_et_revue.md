# Checklist de conformité finale et revue critique

> Simulation pédagogique d'aide à la décision : aucun diagnostic ni traitement médical réel.

## 1. Livrables demandés

| Livrable | Emplacement | État |
|---|---|---|
| A. Dépôt exécutable : un paquet par bloc, orchestrateur, interface, données, scripts, modèles, expériences | `emergency_agent/`, `scripts/`, `experiments/`, `models/`, `results/` | ✅ 111 tests passent ; README en 3 commandes |
| B. Rapport LaTeX de 25 à 35 pages, Overleaf | `docs/report/` (`main.pdf` : 32 pages, pdfLaTeX) | ✅ |
| C. Slides, environ 15 à 20 | `docs/presentation/soutenance.pptx` (18 slides, générateur `build_slides.js`) | ✅ architecture, une partie par membre, slide de démo, avertissement |
| D. 3 scénarios, script minuté, plan B | `scenarios/*.json`, `docs/soutenance/script_demo.md`, `results/scenarios/*.log` | ✅ |
| E. 10 questions et réponses par membre (équipe de 4) | `docs/soutenance/questions_reponses.md`, répartition dans `docs/team.md` | ✅ |
| F. Checklist et revue critique | ce fichier ; matrice détaillée dans l'annexe A du rapport | ✅ |

## 2. Exigences de l'énoncé (vue condensée)

La matrice complète, exigence par exigence (code, test, section), se trouve dans l'**annexe A du rapport**.

| Exigence | Où | Preuve |
|---|---|---|
| Entités, état, mise à jour dynamique (B1) | `environment/`, `contracts/` | `test_environment` |
| Interface structurée convertie en faits (B1) | `interface/streamlit_app.py`, `interface/cli.py`, JSON | `test_interface` |
| KB, conclusions dérivées et non insérées (B2) | `logic/kb.py`, `logic/rules.py` | `test_derived_facts_cannot_be_told` |
| Unification, déduction avec traces, résolution de `RequiresICU(P1)?` (B2) | `logic/unify.py`, `kb.py`, `resolution.py` | `test_unification_*`, `test_resolution_*` |
| `DL_Risk` / `ML_Risk` dans la KB (B2, B3) | règles L01 à L07 | `test_dl_evidence_leads_to_icu` |
| ML : préparation, sélection, découpage, comparaison, évaluation (B3) | `learning/ml/train.py`, `results/ml/` | rapport, ch. 5 |
| DL temporel, rôle distinct du ML (B3) | `learning/dl/`, `results/dl/` | rapport, ch. 6 et 10.3 |
| Formulation de recherche, UCS et A*, heuristique justifiée, comparaison (B4) | `search/`, `experiments/search_comparison.py` | `test_heuristic_is_admissible_and_consistent` |
| Actions STRIPS, plan valide, distinction recherche/planification (B5) | `planning/` | `test_reference_plan_is_valid_and_ordered` |
| Agent intégré, aucune décision isolée (B6) | `agent/orchestrator.py` | `test_without_learning_evidence_no_icu` |
| Scénario complet + scénario dynamique (B6) | `scenarios/s1`, `s2`, `s3` | `test_scenario_*` |
| Avertissement de simulation | interface, CLI, journaux, rapport, slides | `test_interface` |

## 3. Règles de qualité que nous nous sommes fixées

| Règle | Vérification |
|---|---|
| Résultats honnêtes, aucun chiffre inventé | chaque chiffre du rapport et des slides a été recopié depuis `results/*.json` ou les journaux, puis recontrôlé |
| Données synthétiques reproductibles, limites déclarées | graine 42, `docs/data.md`, rapport 5.1 et 11.1 |
| Unification, résolution, déduction écrites par nous, avec traces | `logic/` sans dépendance externe |
| Aucun composant isolé | flux Prediction → Requirement → Allocation → Plan, testé de bout en bout |
| Typage, docstrings, pytest, graines, `requirements.txt` figé, README < 5 commandes | ✅ |
| Rapport conforme au code | relu en vérifiant le code, avec corrections (voir § 5) |

---

## 4. Revue critique (point de vue d'un examinateur exigeant)

Questions qu'un jury sévère peut poser, classées de la plus grave à la moins grave, avec notre position honnête.

### Faiblesses de fond

1. **« Vos modèles apprennent votre propre générateur. »** C'est vrai. Les performances ML et DL mesurent la capacité à retrouver une structure connue, pas une performance clinique. L'avantage du DL est en partie construit, puisque l'étiquette dépend de la tendance. *Défense* : c'est déclaré partout (rapport, data.md, slide 7), la conséquence est mesurée (oracle 0,636 contre 0,889), et l'énoncé autorise à « construire » le jeu de données. *Il ne faut surtout pas* présenter le 0,763 du GRU comme un résultat médical.

2. **« Vos seuils sont arbitraires (p ≥ 0,7, SpO2 < 92, poids du coût). »** C'est vrai. Les seuils cliniques sont inspirés de NEWS2, mais pas validés. Les seuils de confiance et les poids du coût sont des choix de conception. *Ce que nous avons mesuré* : la sensibilité aux poids de priorité (rapport 3 contre 10), et celle du seuil L01/L02 (`experiments/threshold_sensitivity.py`, rapport 10.4, slide 12). Pour τ de 0,5 à 0,9, le rappel Critical de la décision USI passe de 0,885 à 0,487 et la précision de 0,734 à 0,927. τ = 0,6 paraît légèrement meilleur sur le test, mais choisir τ sur le test serait une fuite : nous gardons 0,7, fixé a priori. *Ce qui manque encore* : la sensibilité des seuils cliniques (SpO2, TA).

3. **« Le rappel Critical du ML (0,308) est inacceptable pour un système de triage. »** Seul, oui. *Défense* : le ML n'est jamais seul. Le DL (0,872), la règle R13 et la KB le complètent, et la calibration est indispensable pour que les seuils aient un sens. Nous rapportons la baisse due à la calibration au lieu de la cacher.

4. **« A* est plus lent que UCS : votre heuristique ne sert à rien. »** En temps réel, à nos tailles, c'est exact. A* développe 31 % d'états en moins en moyenne. Nous le présentons comme un compromis entre coût et qualité de l'heuristique, et non comme une victoire. Les expériences s'arrêtent à 10 patients sur des instances aléatoires : nous n'avons pas montré le point de bascule.

5. **« Le modèle temporel est simpliste. »** Une action dure un pas, il n'y a ni parallélisme ni durées, et une ressource sert un seul patient. La conséquence est visible dans le scénario 2 (P2 non servi). C'est assumé, signalé par l'agent et listé dans les perspectives (PDDL 2.1, ressources partagées).

### Faiblesses de présentation à surveiller

6. **Écarts avec les exemples de l'énoncé.**
   - Le ML prédit `Critical 0,89` pour P1, et non `High 0,87`.
   - La SpO2 de la ligne t4 vaut 88 au lieu de 89 (pour rester cohérente avec la description de P1).
   - `AssignDoctor` exige `Allocated(p,d)` plutôt que `PatientWaiting(p)`.

   Ces trois écarts sont expliqués dans le rapport. Il faut les annoncer *avant* qu'on les découvre.

7. **Ordre de l'événement « USI indisponible ».** L'énoncé évoque une panne *avant* le transfert. Dans notre scénario 2, ICU1 tombe juste *après* le transfert de P1 (t=4). C'est un cas plus difficile (le patient doit quitter le lit), mais il faut savoir l'expliquer. Le scénario « avant le transfert » se montre en direct via le formulaire : mettre ICU1 hors service avant d'exécuter `TransferToICU`.

8. **Taille de l'équipe.** L'énoncé indique « Teams of 5 or 6 students ». L'équipe est passée à 4 membres. *À confirmer par écrit avec l'enseignant avant la soutenance.* La répartition a été refaite (`docs/team.md`, rapport ch. 12) : chaque bloc a un seul responsable, et la charge est d'environ 25 points par membre.

9. **Historique Git.** Les commits ont été faits depuis un seul compte et regroupés par bloc. Si le jury examine les contributions individuelles, l'historique ne les montre pas. *Recommandation* : chaque membre doit pouvoir réexpliquer chaque ligne de son module. Les questions de soutenance sont individuelles.

10. **Date limite.** L'énoncé indique « Project Deadline: December 1st, 2026 ». La soutenance est prévue la semaine du 7 décembre. *À vérifier auprès de l'enseignant* : la date de remise du rapport et du dépôt peut différer de celle de la soutenance.

### Points forts à mettre en avant

- **Intégration réelle** : la preuve par résolution de `RequiresICU(P1)` passe par `DL_Risk`, et `ReserveICUBed` exige le fait dérivé `CriticalRisk`. Le test `test_without_learning_evidence_no_icu` montre qu'en retirant l'apprentissage, la décision change.
- **Replanification motivée et parcimonieuse** (scénario 3 : 2 replanifications pour 5 mesures).
- **Expériences qui ont changé la conception** : les poids de priorité, la sélection de variables par permutation, le passage à 5 graines pour GRU contre LSTM.
- **Rigueur** : 111 tests, dont l'optimalité de A* contre la force brute, l'admissibilité vérifiée numériquement, et l'accord entre résolution et chaînage avant.

## 5. Corrections faites pendant la relecture rapport/code

Ces affirmations du premier jet du rapport ont été corrigées après vérification dans le code et les résultats :

- réduction des états par A* : « 25 à 57 % » corrigé en « 31 % en moyenne (9 à 57 %) » ;
- exemple d'unification remplacé par celui que le test vérifie réellement (exemple de l'énoncé) ;
- description du test d'interface alignée sur `test_interface.py` ;
- départage du planificateur complété (nœuds profonds d'abord) ;
- scénario 2 : justification « clinique » du choix du moniteur supprimée. Les deux options ont le même coût, et le départage est arbitraire.

## 6. Risques restants avant la soutenance

| Risque | Mitigation |
|---|---|
| Installation lente de torch le jour J | installer la veille ; plan B avec les journaux enregistrés |
| Équipe de 4 au lieu de 5–6 | confirmation écrite de l'enseignant ; répartition dans `docs/team.md` |
| Question sur une ligne de code non maîtrisée | chaque membre relit son paquet avec `questions_reponses.md` |
| Dépassement du temps | répétition chronométrée avec `script_demo.md` (cible : 23 min) |
| Rapport modifié sur Overleaf avec des chiffres non vérifiés | règle : tout chiffre doit venir de `results/` |
