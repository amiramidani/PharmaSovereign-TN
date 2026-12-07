# PharmaSovereign-TN — livraison V4 (Weeks 1–3)

Branche : `week3-hardening-v4`. Ce document actualise les documents de passation du 6 décembre.

## Validation technique

- 308 tests Python réussis lors de la dernière campagne.
- 293 tests Django réussis, 3 volontairement isolés dans la dernière campagne complète.
- 32 tests Solidity réussis et E2E ERC-1155 isolé avec contrats renforcés.
- REST/JWT/V4/MCP/PostgreSQL validés : consultation synthétique de 127 unités à Sfax, checkpoint enregistré.
- Sept services Docker opérationnels lors de la validation.

Les campagnes ne constituent pas un unique passage sur un même commit. Le reçu E2E historique est conservé dans `reports/week3_hardening_validation.json`.

## Darja : résultats mesurés

Classifieur V4 : 1 792 exemples entraînement, 147 validation, 168 tests (2 107 total). Sur le nouveau test synthétique de 84 phrases : accuracy 82,14 %, F1 macro 80,32 %.

| Routeur hybride (14 phrases synthétiques déjà utilisées) | Avant | Final |
|---|---:|---:|
| Accuracy | 35.71 % | 50.00 % |
| F1 macro | 32.97 % | 48.05 % |
| Faux transferts | 0 | 0 |
| Consultations correctement reconnues | 1 | 3 |

Les clarifications dues aux identifiants manquants sont des décisions métier. Ces mesures ne sont pas une validation indépendante par des locuteurs humains.

## Installation et configuration

Sur un clone neuf uniquement, suivre le guide existant pour la configuration privée des secrets, les migrations, le seed et l’import. Ne pas réinitialiser une base ou une chaîne existante. Configurer dans `.env` :

```dotenv
PHARMA_DARJA_HYBRID=1
PHARMA_DARJA_MODEL=V4
PHARMA_PERSIST_GENERAL_GRAPH=1
```

Après démarrage et migrations, initialiser le stockage des checkpoints (opération idempotente) :

```bash
docker compose exec -T backend python backend/manage.py shell -c "from agent.pharma_checkpoint import initialize_checkpoint_store; initialize_checkpoint_store()"
docker compose exec -T backend python backend/manage.py check
```

Ollama local : qwen2.5:3b. Modèles V1 et V3 conservés. Ne charger que des artefacts joblib de confiance. Pour une nouvelle chaîne, compiler les contrats avec `scripts/build_pharma_contracts.sh` avant le build Docker ; ce script préserve les artefacts existants. Ne pas réutiliser des métadonnées de déploiement incompatibles.

## Périmètre et sécurité

- Commitment salé et signature Ed25519 : mécanismes cryptographiques distincts. Ne pas les appeler preuve ZK complète.
- Transfert ERC-1155 démontré sur Anvil isolé ; aucun transfert physique. Le garde-fou production demeure actif.
- Checkpoints REST et reprise du workflow d’approbation validés ; reprise automatique générale non démontrée.
- La Week 4, les slides et la vidéo restent à intégrer par le groupe.

<!-- V4 FINAL SYNC START -->

## Actualisation anti-diversion et UML

- 5 nouveaux tests anti-diversion et 5 tests gRPC réexécutés : 10/10 réussis dans la base de test. Migration 0008 additive, `makemigrations --check --dry-run` sans modification.
- Le contrôle géographique déterministe conserve une anomalie critique pour une observation HMAC authentifiée incohérente. La lecture est rejetée, sans mutation de la garde ni transaction blockchain. La localisation physique n'est pas attestée.
- UML des modèles et séquences V4 : [06_v4_current_models_and_sequences.md](../uml/06_v4_current_models_and_sequences.md). Les anciens diagrammes restent historiques.
- Pour une installation existante, appliquer `python backend/manage.py migrate --noinput` dans le backend reconstruit avant de recréer les services. Ne jamais utiliser `down -v`.
- Pour reconstruire et tester les contrats renforcés sans changer les déploiements : `bash scripts/test_pharma_solidity_hardening.sh`. Utiliser le répertoire de compilation affiché pour les tests isolés ; les anciens artefacts locaux et contrats déjà déployés ne sont pas remplacés automatiquement. Les preuves précédentes identifient des transactions sur des chaînes de test historiques, pas sur la chaîne métier.
- Les engagements cryptographiques salés répondent à l'option commitment du sujet ; ne pas les confondre avec une preuve ZK complète. L'évaluation Darja synthétique et l'approbation de garde numérique en test ne certifient pas une capacité de production.

<!-- V4 FINAL SYNC END -->
