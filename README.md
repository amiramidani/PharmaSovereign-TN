# PharmaSovereign-TN

> Anticiper les pénuries. Préserver les médicaments.
> Sécuriser la distribution.

Plateforme intelligente de surveillance, de prévision et de traçabilité pharmaceutique en Tunisie.

**ISG Tunis | DS2 2026-2027 | Track 2 | 3LBIS**

---

## Objectif du projet

PharmaSovereign-TN propose une solution intégrée pour accompagner la Pharmacie Centrale de Tunisie (PCT) et les pharmacies hospitalières dans :

- La surveillance de la chaîne du froid.
- La détection des anomalies et des détournements.
- La prévision des pénuries de médicaments à 24 heures.
- La planification du réapprovisionnement interhospitalier.
- La traçabilité numérique sécurisée par blockchain.
- L'assistance intelligente textuelle et vocale en Darja, français et anglais.
- L'automatisation des notifications et des alertes.

## Périmètre géographique

Le prototype couvre cinq établissements pharmaceutiques répartis dans quatre gouvernorats tunisiens.

| Gouvernorat | Établissement |
|---|---|
| Tunis | Pharmacie Centrale de Tunisie |
| Tunis | Hôpital Charles Nicolle |
| Sfax | Hôpital Hédi Chaker |
| Jendouba | Hôpital de Jendouba |
| Tataouine | Hôpital de Tataouine |

L'architecture est extensible à d'autres établissements et gouvernorats.

## Technologies utilisées

| Domaine | Technologies |
|---|---|
| Backend | Django 6, Python |
| API | REST, Strawberry GraphQL, gRPC |
| Base de données | PostgreSQL, Redis |
| Sécurité | JWT, RBAC, HMAC |
| Intelligence artificielle | Ollama, Qwen 2.5:3b, LangGraph |
| Traitement linguistique | Darja V4, Scikit-learn |
| Transcription vocale | Groq Whisper Large V3 (optionnel) |
| Machine Learning | Isolation Forest, Z-Score, Histogram Gradient Boosting |
| Communication agent | FastMCP |
| Blockchain | Solidity, Web3.py, ERC-1155, Foundry Anvil |
| Dashboard | Streamlit, Plotly, SSE |
| Automatisation | n8n, Mailpit |
| Infrastructure | Docker Compose |

## Architecture générale

```mermaid
flowchart TD
    A[Simulateur pharmaceutique] --> B[gRPC]
    C[Dashboard Streamlit] --> D[REST API]
    C --> E[GraphQL API]
    V[Demande vocale] --> W[Groq Whisper optionnel]
    W --> T[Transcription modifiable]
    T --> C

    B --> F[Django 6]
    D --> F
    E --> F

    F <--> G[(PostgreSQL)]
    F <--> H[(Redis)]
    F <--> I[Machine Learning]
    F <--> J[LangGraph Agent]

    J <--> K[Darja V4]
    J <--> L[Ollama - Qwen 2.5:3b]
    J <--> M[FastMCP et Skills]

    J --> N[Validation humaine]
    N --> O[Solidity - Anvil]
    O --> F

    F <--> P[n8n]
    P --> Q[Mailpit]
    F --> R[Flux SSE]
    R --> C
```

Le raisonnement agentique repose sur Ollama local.
Groq intervient uniquement dans la transcription vocale facultative.

## Week 1 - Infrastructure et sécurité

Mise en place des fondations de la plateforme.

- Architecture Django 6 multi-protocole.
- Modélisation des établissements, médicaments, lots, températures et opérations de traçabilité.
- PostgreSQL et Redis avec persistance.
- API REST avec validation et filtrage.
- API GraphQL avec DataLoader.
- Communication gRPC et simulateur de télémétrie.
- Authentification JWT et gestion de quatre rôles.
- Sécurisation des communications par HMAC.
- Diagrammes UML de classes et de séquences.

## Week 2 - Machine Learning, MCP et Skills

Développement des capacités d'analyse pharmaceutique.

- Détection des anomalies de température.
- Isolation Forest, Z-Score et détection hybride.
- Prévision de la demande avec Histogram Gradient Boosting.
- Prévision des pénuries à 24 heures.
- Analyse des stocks et de la demande.
- Génération de données synthétiques pharmaceutiques.
- Évaluation avec Precision, Recall, F1-score et métriques de prévision.
- Serveur FastMCP comprenant cinq outils et deux ressources.
- Trois compétences modulaires pharmaceutiques.
- Intégration des résultats ML avec Django.

## Week 3 - Agent intelligent et blockchain

Développement de l'intelligence agentique et de la traçabilité numérique sécurisée.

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
- Validation expérimentale du transfert de garde numérique ERC-1155 sur une chaîne Anvil isolée.

## Week 4 - Dashboard et automatisation

Intégration des quatre Weeks dans une plateforme pharmaceutique interactive.

- Interface personnalisée aux couleurs pharmaceutiques.
- Tableau de bord et indicateurs métier.
- Carte de surveillance des établissements tunisiens.
- Visualisation des stocks et risques de pénurie.
- Surveillance des températures et anomalies.
- Flux d'événements en temps réel via SSE.
- Assistant textuel et vocal multilingue.
- Transcription facultative avec Groq Whisper Large V3.
- Consentement explicite avant traitement audio externe.
- Transcription modifiable avant envoi à l'agent.
- Historique et inspection des traces LangGraph.
- Vérification des certificats blockchain sur Anvil.
- Notifications automatiques avec n8n.
- Workflows entrants, sortants et planifiés.
- Démonstration des notifications email avec Mailpit.
- Persistance des workflows et notifications.
- Optimisation des calculs ML et du routage de l'agent.
- Validation fonctionnelle et tests de régression.

## Fonctionnalités du dashboard

| Interface | Fonctionnalité |
|---|---|
| Accueil | Indicateurs et navigation |
| Stocks et pénuries | Prévisions historiques et prospectives |
| Chaîne du froid | Températures et anomalies par lot |
| Carte de surveillance | Visualisation géographique |
| Flux temps réel | Événements transmis via SSE |
| Assistant pharmaceutique | Interaction textuelle et vocale |
| Historique de l'agent | Inspection des exécutions LangGraph |
| Traçabilité blockchain | Vérification des reçus numériques |
| Centre d'alertes | Surveillance des notifications |
| Qualité des modèles | Métriques d'évaluation ML |

## Prévision des pénuries

Deux modes de consultation sont disponibles.

### Évaluation historique

Analyse des prévisions réalisées sur les données synthétiques historiques de 2025 et comparaison avec les observations correspondantes.

### Simulation prospective à J+1

- Date de référence actualisée dynamiquement.
- Prévision pour le lendemain.
- Génération d'un historique synthétique de 60 jours.
- Analyse de 150 séries établissement/médicament.
- Utilisation du modèle HGB réellement entraîné.
- Identification des risques et déficits prévisionnels.
- Priorisation du réapprovisionnement.

Cette simulation est reproductible et indépendante de la base PostgreSQL. Elle ne constitue pas une prévision des stocks nationaux réels.

## Assistant intelligent multilingue

L'assistant accepte des demandes en :

- Darja tunisienne.
- Darja écrite en caractères latins.
- Français.
- Anglais.

Le modèle Darja V4 identifie les intentions et participe au routage des demandes vers les fonctionnalités pharmaceutiques appropriées.

Ollama et Qwen 2.5:3b assurent le raisonnement local dans l'architecture LangGraph.

La transcription vocale facultative utilise Groq Whisper Large V3 pour transformer un enregistrement audio en texte modifiable.

### Exemples de demandes

- فما نقص في الدواء في تونس؟
- 9adech ba9i mel dwa fi Sfax?
- Vérifie les pénuries à Sfax.
- Vérifie la température du LOT-003.
- Check medicine shortages in Tunis.

## Résultats de validation

| Indicateur | Résultat |
|---|---:|
| Observations synthétiques de stock | 109 500 |
| Identifiants de médicaments | 30 |
| Établissements pharmaceutiques | 5 |
| Gouvernorats couverts | 4 |
| Séries de stock analysées | 150 |
| Horizon de prévision | 24 heures |
| F1-score historique de prévision des pénuries | 95,38 % |
| WAPE historique de prévision de la demande | 16,64 % |
| Corpus linguistique Darja V4 | 2 107 exemples |
| Contrôles d'acceptation finale W4.15 | 26/26 |
| Tests de régression Django | 28/28 |
| Tests de prévision prospective | 2/2 |
| Tests vocaux et de sécurité | 9/9 |
| Migrations Django | 9/9 |
| Services Docker de base | 7 |
| Service Mailpit optionnel | Validé |
| Initialisation PostgreSQL neuve | Validée |

Ces résultats correspondent aux différentes campagnes de validation réalisées sur les données synthétiques du projet.

Les métriques F1-score et WAPE proviennent de l'évaluation historique. Les tests automatisés Groq utilisent des réponses simulées du fournisseur et ne mesurent pas la précision linguistique réelle de Whisper.

## Installation et utilisation

### Prérequis

- Git
- Docker Desktop ou Docker Engine avec Docker Compose
- Python 3
- Ollama
- Modèle Qwen 2.5:3b
- Clé Groq personnelle (facultative)

### Récupération du projet

```bash
git clone --recurse-submodules https://github.com/amiramidani/PharmaSovereign-TN.git

cd PharmaSovereign-TN
```

### Préparation du modèle local

Après installation et démarrage d'Ollama :

```bash
ollama pull qwen2.5:3b
```

### Démarrage simplifié

Sur un nouveau clone, après installation des prérequis :

```bash
bash scripts/bootstrap.sh
```

Le script prépare les secrets privés, les services, la base de données, les modèles et le contrat de démonstration.

Les workflows n8n nécessitent un compte local et une configuration initiale des credentials.

Consulter le [guide d'installation complet](docs/final/08_INSTALLATION_FINALE.md) et les [corrections finales](docs/final/09_FINAL_REVIEW_CORRECTIONS.md).

Ne jamais supprimer les volumes Docker d'un environnement existant sans sauvegarde.

### Activation facultative de Groq Whisper

Créer une clé personnelle depuis :

https://console.groq.com/keys

Configurer le fichier privé `.env` :

```env
PHARMA_VOICE_GROQ_ENABLED=1
GROQ_API_KEY=votre_cle_personnelle
```

Puis recréer uniquement les services concernés :

```bash
docker compose up -d --no-deps --force-recreate backend dashboard
```

La transcription Groq nécessite une connexion Internet.

Le raisonnement reste local avec Ollama. Le mode textuel fonctionne également sans Groq.

Ne jamais publier le fichier `.env` ni les clés API.

Utiliser uniquement des enregistrements de démonstration non confidentiels. Le consentement de l'utilisateur est nécessaire avant l'envoi de l'audio au fournisseur externe.

### Interfaces locales

| Service | Adresse |
|---|---|
| Dashboard | http://localhost:8501 |
| Backend Django | http://localhost:8000 |
| GraphQL | http://localhost:8000/graphql/ |
| gRPC | localhost:50051 |
| Anvil | http://localhost:8545 |
| n8n | http://localhost:5678 |
| Mailpit (optionnel) | http://localhost:8025 |

## Structure du projet

| Dossier | Responsabilité |
|---|---|
| `backend/` | Django, modèles, API et sécurité |
| `agent/` | LangGraph, Darja, LLM et Skills |
| `mcp_server/` | Ressources et outils MCP |
| `grpc_service/` | Réception de la télémétrie |
| `protos/` | Contrats Protocol Buffers |
| `contracts/` | Smart contracts et intégration blockchain |
| `dashboard/` | Interface Streamlit |
| `simulator/` | Simulation pharmaceutique |
| `data/` | Données synthétiques |
| `artifacts/` | Modèles entraînés |
| `workflows/` | Automatisation n8n |
| `tests/` | Tests automatisés |
| `scripts/` | Installation, simulation et validation |
| `reports/` | Résultats techniques et métriques |
| `docs/` | Documentation et diagrammes |
| `legacy/` | Anciennes implémentations archivées |

## Diagrammes UML

Les diagrammes finaux sont disponibles en PNG et SVG dans le dossier [`docs/uml/final/`](docs/uml/final/).

### Diagramme de classes

![Diagramme de classes](docs/uml/final/01_class_diagram.png)

### Associations et cardinalités

![Associations UML](docs/uml/final/02_class_relations.png)

### Diagrammes de séquences

- [Diagramme de séquence 1](docs/uml/final/03_sequence_1.png)
- [Diagramme de séquence 2](docs/uml/final/04_sequence_2.png)
- [Diagramme de séquence 3](docs/uml/final/05_sequence_3.png)

[Consulter les sources UML et Mermaid](docs/uml/07_final_models_and_week4_sequences.md).

## Documentation technique

- [Guide d'installation](docs/final/08_INSTALLATION_FINALE.md)
- [Validation technique finale](docs/final/07_FINAL_ACCEPTANCE.md)
- [Corrections finales](docs/final/09_FINAL_REVIEW_CORRECTIONS.md)
- [Matrice de conformité](docs/final/02_Matrice_conformite.csv)
- [Diagrammes UML finaux](docs/uml/final/)
- [Simulation prospective à J+1](docs/week4_prospective_simulation.md)
- [Transcription vocale Groq](docs/week4_groq_voice.md)
- [Résultats des tests fonctionnels](reports/final_acceptance_runtime.json)
- [Dernière campagne d'acceptation](reports/final_review_acceptance_runtime.json)
- [Validation des workflows n8n](reports/final_review_boundary.json)
- [Validation de la base neuve](reports/fresh_bootstrap_smoke.json)

## Sécurité et confidentialité

- Authentification JWT.
- Gestion des droits par rôle (RBAC).
- Signature HMAC des données de télémétrie.
- Gestion privée des secrets via `.env`.
- Contrôle des opérations sensibles.
- Validation humaine avant les actions critiques.
- Traçabilité et audit des opérations.
- Consentement explicite pour le traitement audio externe.
- Séparation entre transcription et exécution de l'agent.

## Périmètre et limites du prototype

PharmaSovereign-TN est un prototype académique reposant sur des données pharmaceutiques synthétiques.

Les engagements cryptographiques SHA-256 et les reçus blockchain vérifiables ne constituent pas des preuves Zero-Knowledge complètes.

Le transfert numérique ERC-1155 a été validé expérimentalement sur une chaîne Anvil isolée. Il ne représente pas un transfert physique de médicaments.

La simulation prospective ne représente pas les stocks nationaux réels et reste distincte des données historiques utilisées par l'assistant.

Les notifications email ont été validées dans Mailpit local. L'envoi externe nécessite une configuration supplémentaire. Le chemin du workflow planifié a été testé, mais son déclenchement automatique à l'heure prévue reste à confirmer.

La transcription Groq est facultative et désactivée par défaut dans la configuration distribuée. Sa précision générale en Darja reste à mesurer sur un corpus vocal indépendant.

L'initialisation d'une base PostgreSQL neuve a été testée. Une installation intégrale sur un autre ordinateur reste à confirmer.

## Projet académique

**PharmaSovereign-TN - ISG Tunis**

- Année universitaire : 2026-2027
- Module : DS2
- Track : 2 - PharmaSovereign-TN
- Formation : 3LBIS

Projet consacré à la souveraineté numérique, à l'intelligence artificielle agentique et à la sécurité de la chaîne d'approvisionnement pharmaceutique.

---

**PharmaSovereign-TN**

Anticiper les pénuries. Préserver les médicaments. Sécuriser la distribution.


## Diagramme de cas d'utilisation

![Diagramme de cas d'utilisation](docs/uml/final/06_use_case_diagram.png)

[Description des cas d'utilisation](docs/uml/08_use_cases.md)
