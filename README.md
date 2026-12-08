
# 💊 PharmaSovereign-TN

### Anticiper les pénuries • Préserver les médicaments • Sécuriser la distribution

**ISG Tunis — DS2 2026-2027 | Track 2**

![Django](https://img.shields.io/badge/Django-6-092E20)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![Ollama](https://img.shields.io/badge/AI-Ollama-087B67)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Tests](https://img.shields.io/badge/Acceptance-26%2F26-success)

## 🎯 Présentation

PharmaSovereign-TN est une plateforme intelligente de surveillance et de traçabilité pharmaceutique, conçue pour accompagner la Pharmacie Centrale de Tunisie (PCT) et les pharmacies hospitalières.

Elle combine intelligence artificielle, Machine Learning, communication multi-protocole et blockchain afin de répondre aux problématiques de disponibilité, de qualité et de sécurité des médicaments.

## 💡 Objectifs

- Anticiper les risques de pénurie.
- Surveiller la chaîne du froid.
- Détecter les anomalies et les détournements géographiques.
- Proposer des plans de réapprovisionnement.
- Sécuriser la traçabilité numérique des médicaments.
- Faciliter l'accès aux données grâce à un assistant multilingue.

## 📅 Réalisations du projet

### Week 1 — Infrastructure et sécurité

Construction des fondations techniques de la plateforme.

- Architecture Django 6 multi-protocole.
- Modélisation des données pharmaceutiques et diagrammes UML.
- PostgreSQL et Redis.
- API REST et GraphQL avec DataLoader.
- Communication gRPC et simulateur de télémétrie.
- Authentification JWT et contrôle d'accès à quatre rôles.
- Validation des données et contraintes d'intégrité.

### Week 2 — Machine Learning, MCP et Skills

Développement des capacités d'analyse et de prévision.

- Détection des anomalies par Isolation Forest, Z-Score et approche hybride.
- Prévision des pénuries de médicaments à 24 heures.
- Analyse des stocks, de la demande et des déficits.
- Génération et exploitation de données synthétiques.
- Évaluation des modèles : Precision, Recall, F1-score et WAPE.
- Serveur FastMCP avec cinq outils et deux ressources.
- Trois compétences modulaires pharmaceutiques.
- Intégration des modèles ML avec Django.

### Week 3 — Intelligence agentique et blockchain

Développement d'un agent pharmaceutique souverain et sécurisé.

- Agent LangGraph avec persistance PostgreSQL.
- LLM local Qwen 2.5:3b via Ollama.
- Entraînement supervisé du modèle Darja V4 sur un corpus de 2 107 exemples.
- Routage hybride entre classifieur local et LLM.
- Consultation intelligente des stocks, pénuries et lots via MCP.
- Planification du réapprovisionnement interhospitalier.
- Validation humaine des opérations sensibles.
- Contrôle de provenance et attestations numériques.
- Détection des détournements géographiques.
- Commitments cryptographiques SHA-256.
- Smart contracts Solidity et reçus vérifiables sur Anvil.
- Validation expérimentale de la garde numérique ERC-1155 sur une blockchain isolée.

### Week 4 — Dashboard, automatisation et intégration

Transformation des composants techniques en une plateforme métier interactive.

- Interface personnalisée aux couleurs pharmaceutiques.
- Tableau de bord et indicateurs de surveillance.
- Carte géographique des établissements tunisiens.
- Consultation des stocks et prévisions de pénurie.
- Surveillance des températures et anomalies.
- Streaming des événements en temps réel via SSE.
- Assistant textuel en Darja, français et anglais.
- Présentation lisible des résultats de l'agent.
- Historique des exécutions et inspection des traces.
- Vérificateur de certificats blockchain.
- Notifications automatiques et persistantes via n8n.
- Optimisation des calculs ML et des temps de réponse.
- Intégration et validation fonctionnelle des quatre Weeks.

## 🛠️ Technologies utilisées

| Composant | Technologies |
|---|---|
| Backend | Django 6, Python |
| API | REST, GraphQL, gRPC |
| Base de données | PostgreSQL, Redis |
| Intelligence artificielle | Ollama, Qwen 2.5:3b, LangGraph |
| Machine Learning | Scikit-learn, Isolation Forest, Z-Score |
| NLP | Darja V4, régression logistique, TF-IDF |
| Communication agentique | FastMCP |
| Blockchain | Solidity, Web3.py, ERC-1155, Foundry Anvil |
| Interface | Streamlit, Plotly, SSE |
| Automatisation | n8n |
| Sécurité | JWT, RBAC, HMAC, Ed25519 |
| Infrastructure | Docker Compose |

## 📊 Résultats et validation

| Indicateur | Résultat |
|---|---:|
| Observations synthétiques de stock | 109 500 |
| Identifiants de médicaments | 30 |
| Établissements pharmaceutiques | 5 |
| Horizon de prévision | 24 heures |
| F1-score de prévision des pénuries | 95,38 % |
| WAPE de prévision de la demande | 16,64 % |
| Corpus linguistique Darja V4 | 2 107 exemples |
| Contrôles d'acceptation finale | 26/26 |
| Migrations Django | 9/9 |
| Services Docker de la version textuelle | 7/7 |
| Initialisation PostgreSQL neuve | Validée |

Les résultats ML sont obtenus sur les données synthétiques d'évaluation du projet.

### Performances de l'assistant

| Opération | Temps mesuré |
|---|---:|
| Vérification d'un lot | 4,51 s |
| Consultation du stock | 4,66 à 5,78 s |
| Prévision des pénuries | 6,34 à 19,35 s |
| Surveillance de la chaîne du froid | 9,26 s |
| Traitement d'une demande ambiguë | 0,21 s |
| Proposition de réapprovisionnement | 37,22 s |

## 🚀 Installation et utilisation

Cloner la version finale du projet :

```bash
git clone --recurse-submodules -b week1-4-integration https://github.com/amiramidani/PharmaSovereign-TN.git
cd PharmaSovereign-TN
```

Suivre le [guide d'installation complet](docs/final/08_INSTALLATION_FINALE.md) pour configurer l'environnement, initialiser PostgreSQL, importer les données, préparer Ollama, Anvil et n8n.

### Interfaces locales

| Service | Adresse |
|---|---|
| Dashboard | http://localhost:8501 |
| Backend Django | http://localhost:8000 |
| GraphQL | http://localhost:8000/graphql/ |
| gRPC | localhost:50051 |
| Blockchain Anvil | http://localhost:8545 |
| Automatisation n8n | http://localhost:5678 |

## 📚 Documentation

- [Guide d'installation](docs/final/08_INSTALLATION_FINALE.md)
- [Rapport de validation finale](docs/final/07_FINAL_ACCEPTANCE.md)
- [Diagrammes UML et séquences](docs/uml/07_final_models_and_week4_sequences.md)
- [Résultats des tests fonctionnels](reports/final_acceptance_runtime.json)
- [Validation de l'initialisation PostgreSQL](reports/fresh_bootstrap_smoke.json)

## 🔐 Périmètre et sécurité

PharmaSovereign-TN est un prototype académique utilisant des données synthétiques.

Les opérations sensibles nécessitent une validation humaine et des éléments de preuve suffisants.

La blockchain utilise des commitments cryptographiques et des certificats vérifiables. Elle ne constitue pas une preuve Zero-Knowledge complète.

La reconnaissance vocale locale demeure expérimentale et désactivée par défaut. Les scénarios de consultation textuelle multilingue ont été validés.

L'initialisation d'une base PostgreSQL neuve a été vérifiée. La reproductibilité intégrale sur un autre ordinateur reste à confirmer.

---

**PharmaSovereign-TN — ISG Tunis | 2026-2027**

*Intelligence artificielle souveraine au service de la sécurité pharmaceutique.*
