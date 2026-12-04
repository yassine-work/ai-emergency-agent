# Architecture et contrats d'interface

> Simulation pédagogique d'aide à la décision : aucun diagnostic ni traitement médical réel.

## Flux de décision (un cycle de l'agent)

```
Interface (Streamlit / CLI / JSON)
   │  saisie validée (pydantic) → Event
   ▼
Agent (Bloc 6) ── perceive(event) → met à jour HospitalState (Bloc 1)
   │
   ├─► ML (Bloc 3)  : snapshot courant      → Prediction(source="ML") → fait ML_Risk(P, classe, p)
   ├─► DL (Bloc 3)  : historique des constantes → Prediction(source="DL") → fait DL_Risk(P, classe, p)
   │
   ├─► KB (Bloc 2)  : faits de perception + faits ML/DL + règles
   │                  chaînage avant (traces) ; résolution pour les requêtes (trace)
   │                  → Requirement par patient (priorité, besoins, justification)
   │
   ├─► Recherche (Bloc 4) : Requirements + ressources disponibles → Allocation (UCS / A*)
   │
   ├─► Planification (Bloc 5) : Allocation + état → Plan STRIPS validé
   │
   └─► Exécution pas à pas (1 action / tick). À chaque événement : mise à jour, nouvelle
       prédiction des patients concernés, nouveau raisonnement ; si les besoins changent ou
       si une précondition d'une action restante est violée → nouvelle recherche + nouveau plan.
       Chaque cycle produit un DecisionTrace.
```

## Contrats (module `emergency_agent/contracts/`)

| Contrat | Produit par | Consommé par |
|---|---|---|
| `Patient`, `Resource`, `HospitalState` | Interface, Bloc 1 | Tous |
| `Event` (`patient_arrival`, `resource_status_change`, `vitals_update`) | Interface, scénarios | Agent |
| `Prediction` → `FactRecord` (`ML_Risk`, `DL_Risk`) | ML, DL | KB |
| `FactRecord` | Bloc 1 (perception), KB (dérivés) | KB, UI, traces |
| `Requirement` / `ResourceNeed` | KB (Bloc 2) | Recherche |
| `Allocation` (+ `SearchStats`) | Recherche | Planification, UI |
| `Plan` / `PlanStep` | Planification | Agent (exécution), UI |
| `DecisionTrace` | Agent | UI, journaux, rapport |
| `Scenario` | `scripts/build_scenarios.py` | Agent, tests |

Les schémas JSON complets sont générés dans `docs/schemas/` par `scripts/export_schemas.py`.

## Choix de modélisation importants

1. **Disponibilité dérivée.** Une ressource stocke `operational` (en service ou non), jamais
   « libre ». `Available(r)` ⇔ `operational(r)` ∧ `r` n'est affectée à personne. Un état
   incohérent (ressource libre *et* affectée) est donc impossible.
2. **Ressources exclusives.** Chaque ressource sert au plus un patient à la fois. Les invariants
   sont vérifiés à la construction de `HospitalState`.
3. **Historique des constantes.** `Patient.vitals_history` contient au moins une mesure ; la
   dernière est l'état courant (utilisée par le ML), la séquence complète est utilisée par le DL.
   `VitalsRecord.t` est un indice de mesure propre au patient, indépendant de l'horloge de simulation.
4. **Vocabulaire contrôlé.** Symptômes, types de ressources, spécialités et niveaux de risque sont
   des énumérations : une saisie inconnue est rejetée par l'interface. `to_symbol("chest_pain")`
   donne la constante `ChestPain` de la KB.
5. **Les conclusions ne sont jamais saisies.** L'interface et le Bloc 1 ne produisent que des faits
   d'origine `perception`. `LowBloodPressure`, `HighRisk`, `RequiresICU`, etc. sont *dérivés* par
   les règles du Bloc 2 à partir des valeurs numériques et des faits ML/DL.

## Données des scénarios

- Scénarios 1 et 2 : l'historique de P1 reprend le tableau de l'énoncé (Bloc 3) pour t1..t4. La SpO2
  de t4 vaut 88 % (au lieu de 89 %) pour correspondre à la description de P1 dans l'énoncé (« SpO2 = 88 % »).
- Scénario 3 : P1 arrive avec trois mesures stables, **inventées pour le récit**, puis les cinq lignes du
  tableau arrivent une à une (mesures 4 à 8). Raison : avec seulement les lignes t1..t3, les deux modèles
  classent déjà P1 Critique, car la dégradation y est déjà nette. Aucun changement de prédiction ne serait
  alors observable.
- En plus des ressources de l'énoncé (2 médecins dont un cardiologue, 2 lits d'urgence, 1 lit
  USI), on modélise 2 infirmiers, 1 salle d'examen et 1 moniteur, car le Bloc 1 demande de représenter
  infirmiers et équipements.
