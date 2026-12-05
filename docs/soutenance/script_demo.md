# Script de démonstration minuté (pilote : E1 Oussama LEJMI ; commentaire des prédictions ML/DL : E3 Raef FAHEM)

> Simulation pédagogique d'aide à la décision : aucun diagnostic ni traitement médical réel. Données simulées.

Durée totale de la démonstration : **7 minutes**, dans une soutenance d'environ 20 minutes (slides, puis démo, puis questions).

## Préparation (la veille, puis 10 minutes avant)

| Vérification | Commande | Résultat attendu |
|---|---|---|
| Environnement | `source .venv/bin/activate && pytest -q` | `111 passed` |
| Interface | `streamlit run emergency_agent/interface/streamlit_app.py` | page ouverte, bandeau d'avertissement visible |
| Plan B prêt | `ls results/scenarios/*.log` | 3 journaux (s1, s2, s3) |
| Terminal de secours | second terminal ouvert à la racine du dépôt, police agrandie | – |

- Ouvrir l'onglet du navigateur **avant** la soutenance (le premier chargement prend environ 10 s, le temps de charger les modèles).
- Zoom du navigateur à 125 %. Couper les notifications.
- Dans la barre latérale, garder **A\*** comme algorithme.

## Déroulé

### 0:00 – 2:00 · Scénario 1 : référence de l'énoncé (`s1_reference.json`)

1. Sélectionner `s1_reference.json`, puis cliquer sur **Charger / réinitialiser**.
2. Onglet **État & saisie** : « P1, 72 ans, douleur thoracique, dyspnée, TAS 90, SpO2 88 % ; 2 médecins, 2 lits, 1 lit USI. »
3. Onglet **Prédictions ML/DL** : « Le DL voit la séquence : `DL_Risk(P1,Critical,0.99)`. Le ML voit l'instantané : `ML_Risk(P1,Critical,0.89)`. Ce sont des preuves, pas des décisions. »
4. Onglet **Base de connaissances** : dans le champ de requête, `RequiresICU(P1)`. Lire les 3 étapes de résolution (C15 + C14, puis C16 + C12, puis C18 + C1, et enfin □).
5. Onglet **Recherche** : « P1 ← ICU1, D1 cardiologue, N1 ; P2 ← ER1, D2 ; P3 ← EX1. » Cliquer sur **Comparer UCS / A\* / glouton** : même coût, A\* développe moins d'états.
6. Onglet **Plan** : 13 actions, celles de P1 d'abord. Montrer les préconditions de `ReserveICUBed`.

### 2:00 – 5:00 · Scénario 2 : nouveau patient critique, puis panne de l'USI

1. Sélectionner `s2_new_critical_icu_down.json`, puis **Charger**.
2. Cliquer deux fois sur **Action suivante** (ReserveICUBed, puis AssignDoctor).
3. Cliquer sur **Déclencher l'événement suivant** (P4 arrive). Le bandeau bleu affiche : « Replanification : les besoins dérivés par la KB ont changé ».
   - Onglet **Recherche** : P1 garde ICU1 (continuité des soins) ; P4 reçoit ER1 + MON1 en **mode dégradé** ; avertissement « P2 : besoin médecin non satisfait ».
4. Cliquer deux fois sur **Action suivante**, puis sur **Déclencher l'événement suivant** (ICU1 hors service).
   - Le bandeau affiche deux motifs : la ressource ICU1 a changé, **et** le plan restant est invalide (`StartICUMonitoring(P1)` exige `InICU(P1)`).
   - Onglet **Plan** : nouveau plan validé. Onglet **Journal** : les 3 cycles avec leurs motifs.
5. Phrase clé : « L'agent ne continue pas un plan obsolète : il le détecte avec le validateur, et chaque manque est signalé. »

### 5:00 – 7:00 · Scénario 3 : dégradation progressive de P1

1. Sélectionner `s3_p1_deterioration.json`, puis **Charger**. P1 est d'abord stable (Medium : lit d'urgence + médecin).
2. Alterner **Action suivante** et **Déclencher l'événement suivant** :
   - t1 : ML High 0,52 + douleur thoracique, donc la règle L07 (de l'énoncé) déclenche l'urgence et le cardiologue ; replanification ;
   - t2 : DL 0,96 ≥ 0,7, donc `CriticalRisk(P1)` puis `RequiresICU(P1)` ; le plan commence par `VacateBed(P1,ER1)` ;
   - t3 : ML 0,78, besoins inchangés : « poursuite du plan actuel ».
3. Phrase clé : « Le DL a déclenché l'USI une mesure avant le ML, mais c'est le ML qui avait déclenché l'évaluation urgente. Aucun des deux ne suffit seul. »
4. Option, s'il reste 30 s : formulaire **Disponibilité d'une ressource**, mettre D2 hors service et montrer la replanification immédiate.

## Plan B (si l'interface ne démarre pas ou se bloque)

1. **Terminal, en direct** (2 à 3 s par scénario) :
   ```bash
   python -m emergency_agent.interface.cli run scenarios/s1_reference.json --short
   python -m emergency_agent.interface.cli run scenarios/s2_new_critical_icu_down.json --short
   python -m emergency_agent.interface.cli prove scenarios/s1_reference.json "RequiresICU(x)"
   ```
2. **Si Python lui-même échoue** : ouvrir les journaux enregistrés, produits par `python scripts/run_scenarios.py` :
   - `results/scenarios/s1_reference.log` (104 lignes) : preuve de résolution, allocation, plan ;
   - `results/scenarios/s2_new_critical_icu_down.log` (289 lignes) : cycles 2 et 3, lignes « motif : » ;
   - `results/scenarios/s3_p1_deterioration.log` (186 lignes) : lignes « [CHANGEMENT t=…] » et « [DÉCISION] ».
3. **Si aucune machine ne fonctionne** : les slides 14 à 16 contiennent les chiffres réels des trois scénarios.

Repères pour naviguer dans les journaux : `grep -n "CYCLE\|motif\|←\|⚠" results/scenarios/s2_new_critical_icu_down.log`.

## Répartition de la parole pendant la soutenance (équipe de 4, ≈ 24 min)

| Temps | Qui | Slides |
|---|---|---|
| 0:00 – 3:30 | E1 (Oussama LEJMI) | 1–4 (problème, architecture, cycle, Bloc 1) |
| 3:30 – 6:30 | E2 (Wissem MEKKI) | 5–6 (logique, résolution) |
| 6:30 – 11:30 | E3 (Raef FAHEM) | 7–10 (données, ML, DL, GRU contre LSTM) |
| 11:30 – 14:00 | E4 (Yassine TRABELSI) | 11–12 (recherche, sensibilité du seuil) |
| 14:00 – 15:30 | E2 (Wissem MEKKI) | 13 (planification STRIPS) |
| 15:30 – 22:30 | E1 (Oussama LEJMI, pilote) + E3 (Raef FAHEM) | 14–16 + démonstration en direct (E3 commente les prédictions et le scénario 3) |
| 22:30 – 23:30 | E1 (Oussama LEJMI) | 17–18 (limites, conclusion) |

Chaque membre parle environ 5 à 7 minutes au total. E2 intervient deux fois (logique, puis
planification) pour garder l'ordre logique des blocs : recherche (E4) avant planification (E2).
