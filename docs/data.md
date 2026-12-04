# Fiche descriptive des données (datasheet) — responsable : E3

> **Les données sont entièrement simulées.** Aucune donnée de patient réel n'est utilisée.
> Simulation pédagogique d'aide à la décision : aucun diagnostic ni traitement médical réel.

## Pourquoi des données synthétiques

Aucun jeu de données public ne fournit à la fois :
1. des instantanés tabulaires (âge, constantes, symptômes) ;
2. des séries temporelles des mêmes patients ;
3. une étiquette de risque en 4 classes (Low / Medium / High / Critical).

C'est pourtant ce qu'exige la comparaison ML/DL de l'énoncé. Les jeux cliniques réels (MIMIC, eICU)
demandent en plus une habilitation et une formation, ce qui est incompatible avec le calendrier.
Nous avons donc écrit un générateur reproductible : `emergency_agent/learning/data/generator.py`.

## Génération

```bash
python scripts/generate_data.py      # 6 000 patients, graine 42 -> data/generated/
```

| Élément | Valeur |
|---|---|
| Patients | 6 000 (graine 42, générateur PCG64 de NumPy) |
| Découpage | 80 % entraînement / 20 % test, stratifié, **identique pour ML et DL** (4 800 / 1 200) |
| Classes | Low 52,5 % · Medium 29,2 % · High 11,8 % · Critical 6,5 % (déséquilibre volontaire) |
| Séquences | 8 mesures × 5 constantes (FC, TA systolique, SpO2, température, FR) |
| Tabulaire | âge, 5 constantes (dernière mesure), 10 symptômes binaires, 2 variables non informatives |

## Modèle latent (variables cachées, jamais données aux modèles)

- `condition` ∈ {cardiaque, respiratoire, infectieuse, abdominale, mineure} : décide **quelles**
  constantes s'écartent de la normale et **quels** symptômes sont probables.
- Sévérité `s_t = s0 + drift · t` (avec un petit bruit), bornée à [0, 1]. Chaque patient est
  *en amélioration* (20 %), *stable* (55 %) ou *en dégradation* (25 %).
- Constantes = valeur de base + écart propre à la condition × `s_t` + effet de l'âge + profil
  individuel + bruit de mesure.

**Étiquette** : `score = s_T + 3 · max(drift, 0) + 0,08 · [âge ≥ 65]`, découpé aux seuils 0,32 / 0,55 / 0,74.
C'est la sévérité **projetée à court terme** : un patient qui se dégrade est plus à risque qu'un patient
stable avec les mêmes constantes. 4 % des étiquettes sont ensuite déplacées vers une classe voisine
(bruit d'annotation).

## Imperfections introduites volontairement

| Imperfection | Rôle dans le projet |
|---|---|
| 3 % de valeurs manquantes (constantes tabulaires) | justifie l'imputation par la médiane (prétraitement) |
| `arrival_hour`, `weight_kg` sans lien avec l'étiquette | vérifie que la sélection de variables les écarte (c'est le cas) |
| Bruit de mesure, profil individuel, symptômes parasites (3 %) | évite un problème trivial |
| Bruit d'étiquette (4 %) | plafond réaliste : aucun modèle ne peut atteindre 100 % |
| Déséquilibre des classes | justifie `class_weight`, le F1 macro et le rappel de la classe Critical |

## Ce que les données permettent de mesurer (résultats réels)

L'analyse « oracle » de `results/ml/ml_report.json` est un diagnostic qui utilise les variables cachées
et n'est jamais déployé. Avec la sévérité finale, la tendance et l'âge, le F1 macro maximal est de
**0,889**. Sans la tendance, il tombe à **0,636**. Une part importante du risque est donc invisible dans
un seul instantané : c'est la justification mesurée de la complémentarité ML/DL (instantané contre séquence).

## Limites (à reprendre dans le rapport)

1. **Circularité** : les modèles apprennent les règles du générateur. Les performances mesurent la capacité
   à retrouver une structure connue, **pas** une performance clinique.
2. **Seuils et poids inventés** : ils sont plausibles, inspirés des scores d'alerte précoce (NEWS2, qSOFA),
   mais non validés cliniquement.
3. **Avantage du DL par construction** : l'étiquette dépend de la tendance. C'est un choix assumé
   (principe de la surveillance continue), et il doit être présenté comme tel.
4. **Pas de dérive de population** : train et test proviennent de la même distribution, donc les
   performances seraient plus faibles sur des données réelles.
5. **Indépendance des patients** et absence de traitements qui modifieraient la trajectoire.
