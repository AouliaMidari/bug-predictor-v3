# Checklist de rendu (deadline : dimanche 6 décembre 2026, 23h59 — à confirmer avec l'enseignant, la capture indique aussi « lundi »)

## Dépôt GitHub
- [ ] `pip freeze` de l'environnement d'entraînement → versions figées dans `requirements.txt`
- [ ] Notebooks 01, 02, 03 exécutés **avec leurs sorties** (graphiques visibles sur GitHub)
- [ ] `models/`, `reports/`, `data/sample/exemple_kc1.csv` présents ; `data/raw/` ignoré
- [ ] `pytest -q` passe en entier
- [ ] README : captures d'écran de l'interface ajoutées, noms des membres
- [ ] Dépôt public (ou enseignant invité)

## Rapport PDF (plan conseillé)
1. **Introduction générale** : problème, objectif, plan.
2. **Contexte général** : prédiction de défauts, jeux NASA MDP, travaux liés (Menzies et al. ; Shepperd et al. sur la qualité des données NASA).
3. **Analyse et conception** : cahier des charges, architecture (schéma), description JM1/KC1 (tailles, taux de bugs, nettoyage : chiffres du notebook 01), protocole sans fuite de données.
4. **Approche proposée** : prétraitement (log, standardisation), 6 modèles, validation croisée, choix du seuil, règle de l'écart-type, classement (Precision@k, lift), explication des prédictions.
5. **Mise en œuvre** : tableaux (CV, KC1, baselines, colinéarité), courbes ROC/PR/gain, matrice de confusion, calibration, captures de l'interface, API, tests, module Git.
6. **Conclusion générale** : bilan honnête (performances modestes, baseline), limites, perspectives (jeu de données Python étiqueté via Git, métriques de processus).
- Figures numérotées et légendées, table des matières, bibliographie, contribution de chaque membre, relecture orthographique.
