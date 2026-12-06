# Agent intelligent intégré pour la gestion des urgences (GL4 — IA)

> **Avertissement.** Simulation pédagogique d'aide à la décision. Ce système ne fournit aucun
> diagnostic médical ni aucune recommandation de traitement réels. Les données patients sont simulées.

Un agent unique qui combine représentation des connaissances, raisonnement logique (déduction,
unification, résolution), apprentissage automatique, apprentissage profond, recherche et
planification. Son but : allouer les ressources limitées d'un service d'urgences simulé et
s'adapter quand l'environnement change.

## Installation et exécution

Prérequis : Python 3.12 (testé). Sous Windows, remplacer `source .venv/bin/activate` par `.venv\Scripts\activate`.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
pytest
```

*(Avec `uv` : `uv venv --python 3.12 .venv && uv pip install --index-strategy unsafe-best-match -r requirements.txt -e .`.
L'option est nécessaire parce que `requirements.txt` ajoute l'index officiel PyTorch CPU.)*

Noms des membres (rapport + slides) : `python scripts/set_team_names.py "Nom 1" "Nom 2" "Nom 3" "Nom 4"` (équipe de 4, répartition dans `docs/team.md`).

Les modèles entraînés sont fournis dans `models/`. Pour tout régénérer depuis zéro (≈ 1 min sur CPU) :

```bash
python scripts/generate_data.py                 # données simulées (graine 42)
python -m emergency_agent.learning.ml.train     # ML : sélection, comparaison, calibration -> results/ml/
python -m emergency_agent.learning.dl.train     # DL : GRU + références -> results/dl/
python experiments/dl_seed_variance.py          # GRU vs LSTM sur 5 graines
python experiments/search_comparison.py         # UCS vs A* vs glouton -> results/search/
python experiments/threshold_sensitivity.py     # sensibilité du seuil L01/L02 -> results/sensitivity/
```

## Démonstration

```bash
streamlit run emergency_agent/interface/streamlit_app.py                         # interface web
python -m emergency_agent.interface.cli run scenarios/s2_new_critical_icu_down.json --short
python -m emergency_agent.interface.cli prove scenarios/s1_reference.json "RequiresICU(x)"
python scripts/run_scenarios.py      # rejoue les 3 scénarios -> results/scenarios/*.log (plan B)
```

L'interface web permet de charger un scénario, d'exécuter le plan action par action, de déclencher
les événements du scénario, d'ajouter un patient, de mettre une ressource hors service et de saisir
de nouvelles constantes. Chaque saisie est validée, convertie en faits de la KB, puis l'agent
réévalue et replanifie si nécessaire. Les journaux enregistrés des trois scénarios se trouvent dans
`results/scenarios/` et servent de plan B si la démonstration en direct échoue.

## Structure du dépôt

| Dossier | Contenu | Responsable |
|---|---|---|
| `emergency_agent/contracts/` | Contrats de données partagés (pydantic), source unique de vérité | E1 (validé par tous) |
| `emergency_agent/environment/` | Bloc 1 : état du monde, événements, conversion état → faits, objectifs | E1 |
| `emergency_agent/logic/` | Bloc 2 : unification, base de connaissances, chaînage avant, résolution tracée | E2 |
| `emergency_agent/learning/data/` | Générateur de données synthétiques commun (tabulaire + séries temporelles) | E3 |
| `emergency_agent/learning/ml/` | Bloc 3 ML : prédiction du risque sur données tabulaires → `ML_Risk` | E3 |
| `emergency_agent/learning/dl/` | Bloc 3 DL : GRU/LSTM sur les séries de constantes → `DL_Risk` | E3 |
| `emergency_agent/search/` | Bloc 4 : allocation de ressources par UCS et A* | E4 |
| `emergency_agent/planning/` | Bloc 5 : planification STRIPS et validation de plan | E2 |
| `emergency_agent/agent/` | Bloc 6 : orchestrateur, détection de changement, replanification | E1 |
| `emergency_agent/interface/` | Interface Streamlit / CLI / JSON | E1 |
| `scenarios/` | Scénarios JSON de démonstration (générés par `scripts/build_scenarios.py`) | E2 |
| `scripts/` | Scripts utilitaires (scénarios, schémas JSON, données, entraînement) | tous |
| `experiments/` | Expériences reproductibles (ML, DL, recherche, sensibilité) | E3, E4 |
| `models/` | Modèles entraînés sauvegardés | E3 |
| `tests/` | Tests unitaires et d'intégration (pytest) | E2 + chaque auteur |
| `docs/` | Rapport LaTeX, schémas JSON, architecture, présentation | E4 (rapport, slides) |
| `docs/report/` | Rapport LaTeX (Overleaf, pdfLaTeX) et `main.pdf` | E4 |
| `docs/presentation/` | Slides `soutenance.pptx` (`build_slides.js`) et présentation web `soutenance.html` (reveal.js + three.js, hors ligne ; source `web/template.html`, build `web/build_html.py`) | E4 |
| `docs/soutenance/` | Script de démo minuté et plan B, scripts oraux par membre (`scripts_membres.pdf`), questions-réponses, conformité et revue critique | tous |

## Scénarios

| Fichier | Description |
|---|---|
| `scenarios/s1_reference.json` | Exemple de bout en bout de l'énoncé : P1, P2, P3 ; 2 médecins, 2 lits d'urgence, 1 lit USI |
| `scenarios/s2_new_critical_icu_down.json` | Arrivée d'un second patient critique (P4), puis indisponibilité du lit USI |
| `scenarios/s3_p1_deterioration.json` | P1 d'abord stable, puis les 5 lignes du tableau de l'énoncé arrivent une à une (dégradation) |

## Reproductibilité

- Graine globale : `emergency_agent.config.SEED = 42` (`set_global_seed()`).
- Versions figées dans `requirements.txt` : ce sont celles qui ont produit les résultats rapportés.
- Schémas JSON des contrats : `python scripts/export_schemas.py` → `docs/schemas/`.
