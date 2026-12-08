# Diagramme de cas d’utilisation

![Diagramme de cas d’utilisation](final/06_use_case_diagram.png)

[Version SVG](final/06_use_case_diagram.svg)

## Acteurs

- Pharmacien : accès aux données opérationnelles de son établissement.
- Auditeur régional : accès aux données de son gouvernorat.
- Administrateur national : supervision nationale et décisions administratives.
- Agent service : compte technique, soumis aux permissions de chaque API.

## Cas d’utilisation

| Cas | Acteurs représentés |
|---|---|
| S’authentifier | Les quatre rôles |
| Consulter les stocks, pénuries et températures | Les quatre rôles, selon leur périmètre |
| Vérifier un lot GS1 | Les quatre rôles, selon les droits sur le lot |
| Utiliser l’assistant (texte ou voix) | Pharmacien, administrateur, agent service |
| Vérifier un reçu blockchain | Administrateur, agent service |
| Soumettre une demande d’ancrage | Administrateur |
| Approuver ou rejeter une opération | Administrateur |
| Consulter les notifications | Administrateur (API de notifications) |

Ce diagramme simplifié se limite aux quatre rôles RBAC. Les services externes (Groq, Anvil, n8n, simulateur gRPC) et les traitements internes (ML, LangGraph, MCP) sont décrits dans l’architecture et les diagrammes de séquences. Les associations représentent des fonctionnalités et ne remplacent pas les contrôles d’accès des API.

L’assistant peut proposer un réapprovisionnement, sans transfert physique. Les prévisions utilisent des données synthétiques. La voix Groq est facultative et soumise au consentement. La traçabilité repose sur des commitments cryptographiques et non sur une preuve ZK complète.
