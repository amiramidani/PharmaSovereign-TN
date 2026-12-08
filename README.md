# PharmaSovereign-TN

> Anticiper les pénuries. Préserver les médicaments.
> Sécuriser la distribution.

Plateforme intelligente de surveillance, de prévision et
de traçabilité pharmaceutique en Tunisie.

**ISG Tunis | DS2 2026-2027 | Track 2 | 3LBIS**

## Objectif du projet

PharmaSovereign-TN propose une solution intégrée pour
accompagner la Pharmacie Centrale de Tunisie et les
pharmacies hospitalières dans :

- La surveillance de la chaîne du froid.
- La détection des anomalies et des détournements.
- La prévision des pénuries de médicaments.
- La planification du réapprovisionnement.
- La traçabilité numérique sécurisée par blockchain.
- L'assistance intelligente en Darja, français et anglais.

## Technologies utilisées

| Domaine | Technologies |
|---|---|
| Backend | Django 6, Python |
| API | REST, GraphQL, gRPC |
| Base de données | PostgreSQL, Redis |
| Sécurité | JWT, RBAC, HMAC |
| Intelligence artificielle | Ollama, Qwen 2.5:3b, LangGraph |
| Machine Learning | Scikit-learn, Isolation Forest, Z-Score |
| Communication agent | FastMCP |
| Blockchain | Solidity, Web3.py, ERC-1155, Foundry Anvil |
| Dashboard | Streamlit, Plotly, SSE |
| Automatisation | n8n |
| Infrastructure | Docker Compose |

## Week 1 - Infrastructure et sécurité

Mise en place des fondations de la plateforme.

- Architecture Django multi-protocole.
- Modélisation des établissements, médicaments, lots,
  températures et opérations de traçabilité.
- PostgreSQL et Redis.
- API REST avec validation et filtrage.
- API GraphQL avec DataLoader.
- Communication gRPC et simulateur de télémétrie.
- Authentification JWT et gestion de quatre rôles.
- Diagrammes UML de classes et de séquences.

## Week 2 - Machine Learning, MCP et Skills

Développement des capacités d'analyse pharmaceutique.

- Détection des anomalies de température.
- Isolation Forest, Z-Score et détection hybride.
- Prévision des pénuries à 24 heures.
- Analyse des stocks et de la demande.
- Génération de données synthétiques pharmaceutiques.
- Evaluation des modèles avec Precision, Recall,
  F1-score et métriques de prévision.
- Serveur MCP comprenant cinq outils et deux ressources.
- Trois compétences modulaires pharmaceutiques.
- Intégration des résultats ML avec Django.

## Week 3 - Agent intelligent et blockchain

Développement de l'intelligence agentique et de la
traçabilité numérique sécurisée.

- Agent LangGraph avec persistance PostgreSQL.
- Intégration locale d'Ollama et Qwen 2.5:3b.
- Entraînement supervisé du modèle Darja V4.
- Corpus de 2 107 exemples linguistiques.
- Routage hybride entre classifieur local et LLM.
- Consultation des stocks, pénuries et lots via MCP.
- Planification du réapprovisionnement interhospitalier.
- Validation humaine des opérations sensibles.
- Attestations numériques et contrôle de provenance.
- Détection des détournements géographiques.
- Commitments cryptographiques SHA-256.
- Smart contracts Solidity et reçus blockchain.
- Validation expérimentale du transfert de garde
  numérique ERC-1155 sur une chaîne Anvil isolée.

## Week 4 - Dashboard et automatisation

Intégration des quatre Weeks dans une plateforme
pharmaceutique interactive.

- Interface personnalisée aux couleurs pharmaceutiques.
- Tableau de bord et indicateurs métier.
- Carte de surveillance des établissements tunisiens.
- Visualisation des stocks et risques de pénurie.
- Surveillance des températures et anomalies.
- Flux d'événements en temps réel via SSE.
- Assistant textuel en Darja, français et anglais.
- Historique et inspection des traces de l'agent.
- Vérification des certificats blockchain sur Anvil.
- Notifications automatiques avec n8n.
- Persistance des workflows et notifications.
- Optimisation des calculs ML et du routage de l'agent.
- Validation fonctionnelle et tests de régression.

## Résultats de validation

| Indicateur | Résultat |
|---|---:|
| Observations synthétiques de stock | 109 500 |
| Identifiants de médicaments | 30 |
| Etablissements pharmaceutiques | 5 |
| Horizon de prévision | 24 heures |
| F1-score de prévision des pénuries | 95,38 % |
| WAPE de prévision de la demande | 16,64 % |
| Corpus linguistique Darja V4 | 2 107 exemples |
| Contrôles d'acceptation finale | 26/26 |
| Migrations Django | 9/9 |
| Services Docker de la version textuelle | 7/7 |
| Initialisation PostgreSQL neuve | Validée |

Ces résultats correspondent aux campagnes de validation
réalisées sur les données synthétiques du projet.

## Installation et utilisation

Consulter le
[guide d'installation complet](docs/final/08_INSTALLATION_FINALE.md)
pour configurer les services, initialiser la base de données,
charger les modèles et préparer la démonstration.

### Interfaces locales

| Service | Adresse |
|---|---|
| Dashboard | http://localhost:8501 |
| Backend Django | http://localhost:8000 |
| GraphQL | http://localhost:8000/graphql/ |
| gRPC | localhost:50051 |
| Anvil | http://localhost:8545 |
| n8n | http://localhost:5678 |

## Documentation

- [Guide d'installation](docs/final/08_INSTALLATION_FINALE.md)
- [Validation technique finale](docs/final/07_FINAL_ACCEPTANCE.md)
- [Diagrammes UML et séquences](docs/uml/07_final_models_and_week4_sequences.md)
- [Résultats des tests fonctionnels](reports/final_acceptance_runtime.json)
- [Validation de la base neuve](reports/fresh_bootstrap_smoke.json)

## Périmètre du prototype

Les données pharmaceutiques sont synthétiques.
Les opérations sensibles restent soumises à validation humaine.

La traçabilité blockchain repose sur des commitments
cryptographiques et des reçus vérifiables, et non sur
des preuves Zero-Knowledge complètes.

La reconnaissance vocale locale a été expérimentée mais
reste désactivée par défaut. L'assistant textuel constitue
la version fonctionnelle validée.

L'initialisation d'une base PostgreSQL neuve a été testée ;
une installation intégrale sur un autre ordinateur reste
à confirmer.

## Projet académique

PharmaSovereign-TN - ISG Tunis.

DS2 2026-2027 - Track 2.

Souveraineté numérique, intelligence artificielle et
sécurité de la chaîne d'approvisionnement pharmaceutique.

<!-- FINAL REVIEW INSTALLATION -->
## Démarrage simplifié

Sur un **nouveau clone** et après installation des prérequis (Docker Compose, Python 3, Git, Ollama local), lancer `bash scripts/bootstrap.sh`. Le script crée des secrets privés, prépare la base, les modèles et le contrat de démonstration. Les workflows n8n nécessitent un compte local et une configuration initiale des credentials. Voir [les corrections finales](docs/final/09_FINAL_REVIEW_CORRECTIONS.md). Le volume PostgreSQL existant doit toujours être préservé.
