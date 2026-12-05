# Répartition du travail : équipe de 4

> **À confirmer avec l'enseignant** : l'énoncé indique « Teams of 5 or 6 students ». L'équipe est passée
> de 5 à 4 membres ; la répartition ci-dessous remplace celle de la Phase 0.

Charge estimée en points (≈ 100 au total, ≈ 25 par membre). Chaque membre écrit le chapitre du
rapport de son périmètre, présente sa partie et prépare ses questions de soutenance
(`docs/soutenance/questions_reponses.md`).

| Membre | Périmètre technique | Rôle transverse | ≈ pts |
|---|---|---|---|
| **E1** — Oussama LEJMI | Bloc 1 (état, événements, état → faits, objectifs) + Bloc 6 (orchestrateur) + interface Streamlit/CLI | architecture, contrats, intégration ; **pilote de la démonstration et plan B** | 25 |
| **E2** — Wissem MEKKI | Bloc 2 (unification, KB, chaînage avant, résolution, règles) + **Bloc 5** (STRIPS, planificateur, validateur, exécution) + fichiers de scénarios | responsable des tests | 27 |
| **E3** — Raef FAHEM | **Bloc 3 complet** : générateur de données, ML (sélection, comparaison, calibration) et DL (GRU, LSTM, références) | documentation des données | 25 |
| **E4** — Yassine TRABELSI | Bloc 4 (formulation, UCS, A*, heuristique) + expériences (`search_comparison`, `threshold_sensitivity`) | **slides**, **compilation du rapport** | 23 |

## Ce qui a changé par rapport à l'équipe de 5

| Ancien périmètre | Avant | Maintenant | Pourquoi |
|---|---|---|---|
| Bloc 3 DL | E4 | **E3** | le Bloc 3 de l'énoncé (ML + DL) a un seul responsable ; ML et DL partagent les mêmes données |
| Bloc 4 recherche | E5 | **E4** | – |
| Bloc 5 planification | E5 | **E2** | STRIPS = faits logiques (préconditions/effets) : continuité naturelle avec le Bloc 2 |
| Démo minutée, plan B | E4 | **E1** | E1 connaît l'interface et l'orchestrateur |
| Slides | E4 | **E4** (nouveau E4 = ancien E5) | – |
| Compilation du rapport | E3 | **E4** | E3 porte maintenant tout le Bloc 3 |

## Ordre de passage à la soutenance

E1 (problème, architecture, Bloc 1/6) → E2 (logique) → E3 (données, ML, DL) → E4 (recherche, sensibilité)
→ E2 (planification) → E1 + E3 (démonstration) → E1 (conclusion). Détail minuté : `docs/soutenance/script_demo.md`.

## Règle de travail Git recommandée

Chaque membre doit pouvoir réexpliquer chaque ligne de son module : les questions de soutenance sont
individuelles.
