# Répartition du travail (validée en Phase 0)

Charge estimée en points (≈ 100 au total, ≈ 20 par membre). Chaque membre écrit le chapitre du
rapport de son périmètre, présente 3 à 4 minutes et prépare ses 10 questions de soutenance.

| Membre | Périmètre technique | Rôle transverse | ≈ pts |
|---|---|---|---|
| **E1** | Bloc 1 (modèle, état, événements, état → faits, objectifs) + interface Streamlit/CLI + orchestrateur Bloc 6 | Architecture, dépôt, intégration des branches | 21 |
| **E2** | Bloc 2 (unification, KB, chaînage avant, résolution tracée, règles, pont ML/DL) + fichiers des scénarios et tests d'intégration | Responsable des tests | 21 |
| **E3** | Bloc 3 ML + générateur de données synthétiques commun (tabulaire et temporel) | Documentation des données, compilation du rapport LaTeX | 20 |
| **E4** | Bloc 3 DL (GRU, modèles de référence, évaluation, `DL_Risk`) | Présentation, script de démo minuté, plan B | 19 |
| **E5** | Bloc 4 (UCS, A*, heuristique, expériences) + Bloc 5 (STRIPS, planificateur, validateur) | Cohérence rapport/code des blocs 4-5 | 20 |

Différences avec la proposition initiale :
- la compilation du rapport passe de E5 (qui porte deux blocs) à E3 ;
- les fichiers de scénarios et leurs tests passent de E1 à E2 ;
- le générateur de données commun est confié à E3, pour que ML et DL partagent la même « réalité »
  simulée ;
- E4 prend en charge le script de démo et le plan B.

## Règle de travail Git recommandée

Chaque membre commite lui-même le code de son périmètre (branche `feature/<bloc>`, puis merge
request relue par un autre membre). Chacun doit pouvoir réexpliquer chaque ligne de son module :
les questions de soutenance sont individuelles.
