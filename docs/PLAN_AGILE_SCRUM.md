# Organisation Agile/Scrum — Bug Predictor

## 1. Cadre de travail

Le projet est organisé selon une démarche Agile inspirée de Scrum. Les sprints ci-dessous constituent une proposition de pilotage et de traçabilité du travail réalisé ; ils ne prétendent pas remplacer un historique réel de réunions ou de tickets.

- **Product Owner (PO)** : porte la valeur métier, clarifie les besoins et ordonne le Product Backlog.
- **Scrum Master / facilitateur** : facilite les cérémonies, suit les obstacles et veille au respect du cadre.
- **Équipe de développement** : réalise les tâches data/IA, backend, frontend, tests et documentation.
- **Enseignant/encadrant** : partie prenante, valide les attentes pédagogiques et le périmètre académique.

Dans une équipe réduite, une même personne peut cumuler plusieurs rôles. Les responsabilités doivent être indiquées nominativement dans la version remise.

## 2. Product Goal

Livrer un prototype reproductible permettant d'importer des métriques de modules logiciels, d'estimer un score de risque de défaut, de classer les modules à inspecter et de restituer les résultats via une API Flask et une interface Web. Le système est une aide à la priorisation et non un oracle de détection.

## 3. Product Backlog priorisé (MoSCoW)

| ID | User story / exigence | Priorité | Critère d'acceptation vérifiable |
|---|---|---|---|
| US01 | En tant que développeur, je veux importer un CSV afin de classer les modules. | Must | Un CSV valide retourne un résultat trié ; un CSV invalide retourne une erreur explicite. |
| US02 | Je veux saisir les métriques d'un module pour obtenir son score. | Must | Les 21 variables sont contrôlées ; la réponse contient score, classe et niveau de risque. |
| US03 | Je veux consulter les informations du modèle. | Must | `/info` expose les variables et seuils ; `/metrics` expose les mesures disponibles. |
| US04 | Je veux exporter les prédictions afin de préparer une inspection. | Must | Le CSV exporté contient toutes les lignes et les colonnes de résultat. |
| US05 | Je veux analyser du code Python pour explorer les fonctions à risque. | Should | Les fonctions détectées sont classées et accompagnées d'un avertissement sur le caractère expérimental. |
| US06 | Je veux importer des fichiers Python ou une archive ZIP. | Should | Formats, tailles, nombre de fichiers/fonctions et chemins d'archive sont contrôlés. |
| US07 | Je veux comprendre les facteurs associés au score. | Should | Les facteurs sont présentés comme contributions du modèle, sans interprétation causale. |
| US08 | Je veux consulter l'historique Git pour enrichir la priorisation. | Could | Un CSV d'indicateurs d'historique est généré ; le score heuristique est clairement séparé du score ML. |
| US09 | Je veux une authentification multi-utilisateur et une intégration Git distante. | Won't (version actuelle) | Hors périmètre de cette version académique. |
| US10 | Je veux une correction automatique et garantie des bugs. | Won't | Explicitement exclu : impossible à garantir avec le modèle actuel. |

## 4. Estimation T-shirt sizing

L'estimation T-shirt est relative : XS (très faible), S (faible), M (moyenne), L (élevée), XL (très élevée / incertaine). Elle exprime la complexité, pas une durée garantie.

| Élément du backlog | Taille | Justification |
|---|---:|---|
| Import CSV et validation | M | Parsing, schéma strict, erreurs et tests. |
| Prédiction individuelle | S | Réutilisation du pipeline existant et validation des 21 métriques. |
| Classement et export | S | Tri, indicateurs de synthèse et sérialisation CSV. |
| Explicabilité locale | M | Extraction des contributions du pipeline linéaire et présentation prudente. |
| Analyse Python/Radon | L | Correspondance imparfaite entre métriques d'entraînement et métriques Python. |
| Import ZIP sécurisé | L | Traversal, bombes ZIP, tailles décompressées et limites de traitement. |
| Historique Git | L | Parsing de l'historique, heuristiques et biais de mesure. |
| Authentification et intégration Git distante | XL | Sécurité, gestion des identités, secrets et exploitation. |

## 5. Proposition de sprints

| Sprint | Objectif | Livrables attendus | Définition de terminé |
|---|---|---|---|
| Sprint 0 — cadrage | Comprendre le problème et définir le périmètre. | Personas, exigences, MoSCoW, risques, dépôt Git. | Backlog priorisé et critères d'acceptation relus. |
| Sprint 1 — données | Explorer JM1/KC1 et construire les jeux propres. | Notebook 01, rapport de nettoyage, CSV propres. | Nettoyage reproductible, effectifs documentés, absence de fuite connue. |
| Sprint 2 — ML | Comparer, sélectionner et évaluer les modèles. | Notebook 02/03, pipeline sérialisé, métriques et figures. | Validation croisée sur JM1 ; KC1 réservé au test externe. |
| Sprint 3 — API | Exposer le modèle et sécuriser les entrées. | Endpoints Flask, validation CSV/JSON/ZIP, tests API. | Réponses HTTP cohérentes et cas d'erreur testés. |
| Sprint 4 — expérience utilisateur | Finaliser interface, export et explications. | Dashboard, export CSV, documentation d'utilisation. | Parcours de démonstration réalisable de bout en bout. |
| Sprint 5 — stabilisation | Qualité, packaging et rapport académique. | CI, documentation, rapport LaTeX, archive finale. | Tests exécutés dans un environnement propre, limites et versions consignées. |

## 6. Cérémonies et artefacts

- **Sprint Planning** : sélection des items selon la priorité et la capacité réelle.
- **Daily Scrum** : synchronisation courte sur le travail accompli, le prochain travail et les obstacles.
- **Sprint Review** : démonstration d'un incrément fonctionnel à l'encadrant/aux utilisateurs.
- **Sprint Retrospective** : identification d'une amélioration concrète du processus.
- **Product Backlog** : besoins ordonnés et critères d'acceptation.
- **Sprint Backlog** : items et tâches engagés pour le sprint.
- **Increment** : version intégrée, testée et exécutable du produit.

## 7. Definition of Ready (DoR)

Une story est prête si son objectif est compris, ses critères d'acceptation sont testables, ses dépendances sont identifiées, les données/entrées nécessaires sont disponibles et sa taille est discutée.

## 8. Definition of Done (DoD)

Un item est terminé lorsque :
1. le code est intégré et relu ;
2. les tests pertinents sont ajoutés et passent dans l'environnement cible ;
3. les entrées invalides et erreurs attendues sont traitées ;
4. la documentation et les exemples sont mis à jour ;
5. aucune donnée de test externe n'a été utilisée pour régler le modèle ;
6. les limites scientifiques et de sécurité sont indiquées ;
7. l'incrément est démontrable.

## 9. Suivi des risques

| Risque | Probabilité | Impact | Réponse |
|---|---|---|---|
| Décalage de distribution JM1 → KC1 | Élevée | Élevé | Test externe séparé, baselines, validation multi-projets. |
| Déséquilibre de classes | Élevée | Moyen | PR-AUC, rappel, Precision@k, intervalles de confiance. |
| Métriques Radon non alignées | Élevée | Élevé | Marquer le mode Python expérimental ; collecter des données Python étiquetées. |
| ZIP malveillant / surcharge | Moyenne | Élevé | Limites de taille, chemins, nombre d'entrées et tests négatifs. |
| Dépendances non figées | Moyenne | Moyen | Environnement verrouillé et CI sur Python 3.12. |
| Écart entre rapport et artefacts | Moyenne | Élevé | Générer les tableaux depuis les artefacts versionnés et dater chaque exécution. |

## 10. Indicateurs de pilotage

Suivre au minimum : stories terminées / engagées, tests passés / total, couverture (si mesurée), défauts ouverts, durée de traitement d'un CSV de référence, reproductibilité du pipeline et écart entre performances de validation et test externe.




## Rôles Scrum

| Rôle | Personne | Mission |
|---|---|---|
| Product Owner | Aoulia MIDARI | Exprime les besoins, priorise le backlog, valide l'interface |
| Scrum Master | Noura Rifafi | Anime les points d'équipe, suit l'avancement, veille à la qualité (tests et CI) |
| Équipe de développement | Aoulia, Noura, Lamiae | Réalise les sprints, chacune sur son périmètre |
