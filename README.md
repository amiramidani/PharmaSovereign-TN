# PharmaSovereign-TN

### Projet DS2 — 2026/2027 | ISG Tunis | Track 2

Documentation technique et guide de reprise des Weeks 1 et 2.

---

## 1. Présentation du projet

PharmaSovereign-TN est une plateforme intelligente de gestion
et de surveillance de la chaîne d'approvisionnement
pharmaceutique en Tunisie.

### Objectifs

- Assurer la traçabilité des médicaments.
- Surveiller la chaîne du froid.
- Détecter automatiquement les anomalies thermiques.
- Prévoir la demande de médicaments.
- Anticiper les pénuries de stock à 24 heures.
- Fournir des outils intelligents à un agent IA.

---

## 2. Architecture générale

```mermaid
flowchart TD
    A[Simulateur de données] --> B[gRPC]
    B --> C[Django Backend]
    C --> D[(PostgreSQL)]
    C --> E[Machine Learning]
    E --> D
    D --> F[API REST et GraphQL]
    D --> G[Serveur MCP]
    E --> G
    G --> H[Agent IA - Week 3]
    F --> I[Dashboard - Week 4]
    H --> I
```

Les Weeks 1 et 2 constituent la base technique
sur laquelle les Weeks 3 et 4 doivent être construites.

---

## 3. Week 1 — Infrastructure et Backend

### Étape 1 : Configuration de l'environnement

Technologies utilisées :

- Docker et Docker Compose
- Django
- PostgreSQL
- Redis
- Python
- gRPC

Objectif : permettre aux différents services de communiquer
dans un environnement commun et reproductible.

Fichiers principaux :

- `docker-compose.yml`
- `Dockerfile`
- `requirements.txt`
- `.env.example`

### Étape 2 : Modélisation de la base de données

Création des modèles Django permettant de gérer :

| Modèle | Rôle |
|---|---|
| StakeholderUser | Utilisateurs et rôles |
| PharmacyNode | Pharmacies et dépôts |
| MedicineBatch | Lots de médicaments |
| ColdChainReading | Mesures de température |
| CustodyTransfer | Transferts de médicaments |
| AnomalyAndForecastEvent | Anomalies et prévisions |
| AgentLoopExecution | Historique des agents IA |
| OnChainZKReceipt | Informations liées aux preuves blockchain |

Fichier principal :

`backend/tunisovereign_core/models.py`

### Étape 3 : Authentification et sécurité

Mise en place de l'authentification JWT et de quatre rôles.

| Rôle | Responsabilité |
|---|---|
| PHARMACIST | Gestion de sa pharmacie |
| REGIONAL_AUDITOR | Consultation des données régionales |
| NATIONAL_ADMIN | Accès national |
| AGENT_SERVICE | Compte de service pour les agents IA |

Les permissions permettent de limiter l'accès aux données
selon les responsabilités de chaque utilisateur.

### Étape 4 : API REST

Développement et correction des fonctionnalités suivantes :

- Consultation des lots de médicaments.
- Création des lots.
- Vérification des codes GTIN.
- Vérification des dates d'expiration.
- Scan des médicaments.
- Transfert entre pharmacies.
- Protection de l'historique des transferts.

Fichier :

`backend/tunisovereign_core/api_rest.py`

### Étape 5 : GraphQL

Mise en place des requêtes permettant de consulter :

- Les pharmacies.
- Les lots de médicaments.
- Les températures.
- L'historique des transferts.

Utilisation de DataLoader pour optimiser les requêtes.

Fichier :

`backend/tunisovereign_core/schema_graphql.py`

### Étape 6 : gRPC et simulateur

Mise en place de la réception des mesures thermiques.

Fonctionnement :

1. Le simulateur génère des mesures.
2. Les mesures sont transmises au serveur gRPC.
3. Le serveur contrôle les données.
4. Les mesures sont enregistrées dans PostgreSQL.

Fichiers :

- `grpc_service/server.py`
- `protos/tunisovereign.proto`
- `simulator/tunisian_simulator.py`

---

## 4. Week 2 — Machine Learning et Intelligence Artificielle

### Étape 1 : Création du dataset thermique

Génération d'un dataset synthétique de 100 000 observations
pour simuler les conditions de transport et de conservation
des médicaments.

Le dataset contient notamment des températures normales
et des situations anormales.

Fichiers :

- `simulator/ml_dataset.py`
- `data/pharma_cold_chain.csv`

### Étape 2 : Analyse exploratoire des données (EDA)

Analyse des données avant l'entraînement du modèle :

- Statistiques descriptives.
- Distribution des températures.
- Analyse des anomalies.
- Vérification de la qualité des données.
- Création de graphiques.

Fichier :

`scripts/analyze_dataset.py`

### Étape 3 : Feature Engineering

Préparation des variables utilisées par le modèle ML.

Les variables exploitent les mesures historiques
pour détecter les comportements anormaux.

Une attention particulière a été portée à la prévention
du Data Leakage.

Fichiers :

- `backend/tunisovereign_core/pharma_features.py`
- `scripts/prepare_features.py`

### Étape 4 : Entraînement d'Isolation Forest

Isolation Forest est utilisé pour identifier
les comportements thermiques inhabituels.

Le modèle entraîné est sauvegardé pour être réutilisé
sans devoir recommencer l'entraînement.

Fichiers :

- `scripts/train_isolation_forest.py`
- `artifacts/pharma_isolation_forest.joblib`
- `backend/tunisovereign_core/pharma_ml.py`

### Étape 5 : Détection hybride des anomalies

Combinaison de plusieurs méthodes :

| Méthode | Utilité |
|---|---|
| Fixed Threshold | Détecter les températures hors limites |
| Rolling Z-Score | Identifier les variations inhabituelles |
| Isolation Forest | Détecter les anomalies complexes |
| Hybrid OR | Combiner les méthodes de détection |

Pour le scénario de chaîne du froid étudié,
la plage thermique est comprise entre 2 et 8 degrés Celsius.

Les dépassements critiques restent prioritaires.

Fichier :

`backend/tunisovereign_core/pharma_detection.py`

### Étape 6 : Prévision des températures

Développement de prévisions thermiques à plusieurs horizons :

- 15 minutes.
- 30 minutes.
- 60 minutes.

Objectif : anticiper les risques de dépassement
avant leur apparition.

Fichier :

`backend/tunisovereign_core/pharma_forecasting.py`

### Étape 7 : Intégration ML dans Django et gRPC

Le moteur ML est intégré au backend.

```mermaid
flowchart LR
    A[Mesure thermique] --> B[gRPC]
    B --> C[Service ML]
    C --> D[Detection]
    C --> E[Prevision]
    D --> F[(PostgreSQL)]
    E --> F
```

Les nouvelles mesures peuvent être analysées automatiquement
et les événements sont enregistrés dans PostgreSQL.

Une contrainte d'unicité empêche les mesures dupliquées.

Résultats des tests d'intégration :

- 120 mesures thermiques enregistrées.
- 98 événements enregistrés.
- 20 dépassements thermiques enregistrés.
- Aucun doublon détecté lors de l'audit.

Fichiers :

- `backend/tunisovereign_core/pharma_service.py`
- `grpc_service/server.py`
- `scripts/test_week2_grpc.py`

### Étape 8 : Création du dataset des stocks

Création d'un deuxième dataset consacré
aux stocks pharmaceutiques.

| Indicateur | Valeur |
|---|---:|
| Observations | 109 500 |
| Médicaments | 30 |
| Pharmacies et dépôts | 5 |
| Gouvernorats | 4 |
| Jours | 730 |
| Séries temporelles | 150 |

Le dataset contient :

- Stock initial.
- Quantité reçue.
- Demande.
- Quantité distribuée.
- Stock final.
- Demande non satisfaite.
- Indicateur de pénurie.

Les données sont synthétiques.

Fichiers :

- `simulator/inventory_dataset.py`
- `data/pharma_inventory.csv`
- `scripts/analyze_inventory.py`
- `scripts/import_inventory.py`

Un nouveau modèle Django a également été créé :

`MedicineInventorySnapshot`

Il permet de conserver l'historique journalier des stocks.

### Étape 9 : Prévision de la demande

Comparaison de sept configurations de prévision,
incluant des méthodes de référence et des modèles ML.

Méthodes étudiées :

- Persistence.
- Moving Average 7.
- Moving Average 28.
- HistGradientBoostingRegressor.

Le meilleur modèle sur la validation est
HistGradientBoostingRegressor.

Configuration retenue :

| Paramètre | Valeur |
|---|---:|
| Max leaf nodes | 31 |
| Learning rate | 0.05 |
| Max iterations | 200 |
| Random state | 42 |
| Horizon | 24 heures |

Résultats :

| Métrique | Validation | Test final |
|---|---:|---:|
| MAE | 7.50 | 9.80 |
| RMSE | 16.75 | 22.93 |
| WAPE | 16.79 % | 16.64 % |

Fichiers :

- `scripts/train_inventory_forecasting.py`
- `backend/tunisovereign_core/pharma_inventory_features.py`
- `artifacts/pharma_demand_forecast.joblib`

### Étape 10 : Prévision des pénuries à 24 heures

La demande prévue est comparée au stock disponible
et aux réapprovisionnements confirmés.

Formule :

```text
Deficit = max(Demande previsionnelle
              - Stock disponible
              - Reapprovisionnement confirme, 0)
```

Si le déficit est supérieur à zéro,
un risque de pénurie est signalé.

Résultats obtenus sur le test final :

| Indicateur | Résultat |
|---|---:|
| Observations | 16 500 |
| Precision | 95.35 % |
| Recall | 95.40 % |
| F1-score | 95.38 % |
| MAE du déficit | 2.83 |

Ces résultats concernent un scénario synthétique
sans réapprovisionnement confirmé.

Ils ne représentent pas une validation sur des données
pharmaceutiques réelles.

Fichiers :

- `backend/tunisovereign_core/pharma_shortage.py`
- `backend/tunisovereign_core/pharma_inventory_service.py`
- `scripts/evaluate_inventory_shortage.py`
- `scripts/evaluate_inventory_final.py`

---

## 5. Serveur MCP

Le serveur MCP permet à l'agent IA d'accéder
aux fonctionnalités pharmaceutiques.

### Outils disponibles

| Outil | Fonction |
|---|---|
| get_medicine_stock | Consulter le stock |
| forecast_medicine_shortage | Prévoir une pénurie |
| verify_medicine_batch | Vérifier un lot |
| get_cold_chain_alerts | Consulter les alertes thermiques |
| get_critical_shortages | Identifier les pénuries critiques |

Le serveur contient également :

- Deux ressources MCP.
- Un prompt de rééquilibrage des stocks.
- Une connexion aux données PostgreSQL.
- Une connexion au modèle ML sauvegardé.

Les données synthétiques sont distinguées des données réelles.

Fichier principal :

`mcp_server/pct_inventory_mcp.py`

Test d'intégration :

`scripts/test_pct_mcp.py`

---

## 6. Agent Skills

Trois compétences pharmaceutiques ont été développées.

### GS1BarcodeAndLotVerifierSkill

Permet de :

- Vérifier le code GTIN.
- Vérifier l'existence du lot.
- Contrôler la date d'expiration.

### ColdChainThermalDriftSkill

Permet de :

- Analyser les températures.
- Détecter les anomalies thermiques.
- Exploiter Isolation Forest.
- Anticiper les risques thermiques.

### ZKBatchCustodyProverSkill

Permet de :

- Préparer un engagement cryptographique.
- Séparer les informations publiques et privées.
- Préparer la future intégration blockchain.

La preuve ZK complète et sa vérification on-chain
restent à intégrer.

Fichiers :

- `agent/skills/pharma_skills.py`
- `agent/skills/SKILL.md`
- `AGENTS.md`

---

## 7. Résultats et validation

| Élément | Résultat |
|---|---|
| Tests unitaires ML et Skills | 68 tests réussis |
| Tests fonctionnels REST et GraphQL | Réussis |
| Intégration gRPC | Testée |
| Intégration MCP | Testée |
| Modèles ML sauvegardés | 2 |
| Graphiques scientifiques | 14 |
| Dataset thermique | 100 000 observations |
| Dataset des stocks | 109 500 observations |
| F1-score pénuries | 95.38 % |
| Vérification Django | Aucune erreur détectée |
| Migrations Django | 0001 à 0004 appliquées |

Les tests ont notamment vérifié :

- La sécurité et les permissions.
- La conservation des données existantes.
- L'absence de doublons.
- La détection des anomalies.
- La cohérence des prévisions.
- L'intégration des services.

---

## 8. Organisation du repository

```text
PharmaSovereign-TN/
|
|-- agent/           # Agent IA et Agent Skills
|-- artifacts/       # Modeles ML sauvegardes
|-- backend/         # Django, API et services ML
|-- contracts/       # Smart Contracts
|-- dashboard/       # Interface de visualisation
|-- data/            # Datasets synthetiques
|-- docs/            # Documentation technique et UML
|-- grpc_service/    # Serveur gRPC
|-- mcp_server/      # Outils MCP
|-- protos/          # Contrats de communication gRPC
|-- reports/         # Resultats et graphiques
|-- scripts/         # Entrainement et evaluation
|-- simulator/       # Generation des donnees
|-- tests/           # Tests unitaires
|-- workflows/       # Workflows et automatisation
|
|-- AGENTS.md
|-- docker-compose.yml
|-- requirements.txt
|-- README.md
```

---

## 9. Installation et reprise du projet

### Prérequis

- Git.
- Docker Desktop.
- Visual Studio Code.

### Cloner le repository collectif

```bash
git clone https://github.com/eyabenabdelhedi/unisovereign-ds2.git
cd unisovereign-ds2
git switch week2-ml-mcp-skills
```

Si la branche a déjà été fusionnée dans main,
utiliser la version main mise à jour.

### Configuration de l'environnement

```bash
cp -n .env.example .env
```

Vérifier ensuite les paramètres du fichier `.env`
avant de démarrer les services.

Ne jamais publier le fichier `.env` sur GitHub.

### Démarrage des services

```bash
docker compose up -d --build db redis backend grpc-service
```

### Application des migrations

```bash
docker compose exec backend python backend/manage.py migrate
```

### Vérification des services

```bash
docker compose ps
```

### Vérification Django

```bash
docker compose exec backend python backend/manage.py check
```

### Exécution des tests ML et Skills

```bash
docker compose run --rm --no-deps \
-v "$PWD:/workspace" \
-w /workspace \
backend python -m unittest discover \
-s tests -p "test_pharma_*.py" -q
```

Les modèles ML sont déjà entraînés et disponibles
dans le dossier `artifacts/`.

Il n'est pas nécessaire de les réentraîner
pour commencer à utiliser les fonctionnalités.

Attention : les données PostgreSQL locales ne sont pas
automatiquement transférées par GitHub.

Pour initialiser et importer les données de démonstration,
suivre la documentation de livraison.

---

## 10. Documentation disponible

| Document | Contenu |
|---|---|
| [WEEK1_AUDIT.md](docs/WEEK1_AUDIT.md) | Audit Week 1 |
| [WEEK2_REPORT.md](docs/WEEK2_REPORT.md) | Rapport Week 2 |
| [WEEK1_WEEK2_DELIVERY.md](docs/WEEK1_WEEK2_DELIVERY.md) | Guide de livraison |
| [Diagrammes UML](docs/uml/) | Architecture et séquences |
| [Graphiques](reports/figures/) | Résultats scientifiques |
| [AGENTS.md](AGENTS.md) | Instructions pour les agents |
| [SKILL.md](agent/skills/SKILL.md) | Documentation des Skills |

---

## 11. Travail à poursuivre — Week 3

La Week 3 doit exploiter les composants
déjà développés dans les Weeks 1 et 2.

Principaux axes de travail :

- Développer l'orchestration de l'agent IA avec LangGraph.
- Connecter l'agent aux cinq outils MCP.
- Exploiter les trois Agent Skills.
- Exploiter les prévisions des pénuries.
- Générer des recommandations pharmaceutiques.
- Poursuivre l'intégration des Smart Contracts.
- Intégrer les preuves ZK et leur vérification blockchain.
- Enregistrer les exécutions de l'agent.

### Fichiers à consulter en priorité

- `agent/langgraph_agent.py`
- `agent/skills/pharma_skills.py`
- `mcp_server/pct_inventory_mcp.py`
- `AGENTS.md`
- `contracts/`

L'ancien agent est conservé pour la rétrocompatibilité.
Il ne constitue pas encore l'agent pharmaceutique final.

---

## 12. Travail à poursuivre — Week 4

Principaux axes de travail :

- Finaliser le dashboard.
- Afficher les stocks pharmaceutiques.
- Visualiser les anomalies thermiques.
- Afficher les prévisions des pénuries.
- Présenter les recommandations de l'agent IA.
- Développer les visualisations géographiques.
- Intégrer les workflows d'automatisation.
- Réaliser les tests de bout en bout.
- Préparer la démonstration finale.

### Fichiers à consulter en priorité

- `dashboard/`
- `workflows/`
- `reports/`
- `backend/tunisovereign_core/api_rest.py`
- `backend/tunisovereign_core/schema_graphql.py`

Une partie du dashboard peut être développée
en parallèle de la Week 3 grâce aux API existantes.

Les fonctionnalités dépendantes de l'agent IA
devront être intégrées après sa réalisation.

Les livrables exacts des Weeks 3 et 4 doivent être
vérifiés dans l'énoncé du projet.

---

## 13. Recommandations pour les membres de l'équipe

- Ne pas supprimer les migrations existantes.
- Ne pas modifier les modèles ML sans justification.
- Ne pas supprimer les datasets et les rapports existants.
- Créer une branche Git pour chaque nouvelle fonctionnalité.
- Tester les modifications avant chaque merge.
- Conserver la distinction entre données réelles et synthétiques.
- Réutiliser les services existants au lieu de recréer le code.
- Ne pas publier les mots de passe ou les clés privées.

---

## 14. Technologies utilisées

Python | Django | PostgreSQL | Redis | Docker |
REST API | GraphQL | gRPC | Scikit-learn |
Pandas | NumPy | FastMCP | LangGraph

---

## 15. Contribution

Projet académique collaboratif — ISG Tunis.

Contribution personnelle : développement, adaptation,
intégration, tests et documentation des Weeks 1 et 2
de PharmaSovereign-TN.

Le projet conserve l'historique des contributions
et des travaux existants de l'équipe.

---

## 16. État d'avancement

- [x] Week 1 - Infrastructure et Backend
- [x] Week 2 - Machine Learning
- [x] Détection des anomalies thermiques
- [x] Prévision de la demande
- [x] Prévision des pénuries à 24 heures
- [x] Serveur MCP
- [x] Agent Skills
- [x] Tests et documentation
- [ ] Week 3 - Agent IA et Blockchain
- [ ] Week 4 - Dashboard et intégration finale
