# Validation technique finale — PharmaSovereign-TN

Campagne locale enregistrée : **26/26 contrôles réussis**. Ce résultat ne constitue ni une note sur 20 ni une certification de production.

| Contrôle | Résultat | Durée mesurée |
|---|---|---:|
| REST pharmacy-nodes | OK | — |
| REST batches | OK | — |
| REST readings | OK | — |
| REST anomalies | OK | — |
| REST notifications | OK | — |
| REST my-agent-traces | OK | — |
| REST zk-receipts | OK | — |
| GraphQL | OK | — |
| gRPC channel | OK | — |
| Ollama Qwen | OK | — |
| SSE anonymous denied | OK | — |
| SSE authenticated ready | OK | — |
| Anvil certificate | OK | — |
| Persisted n8n notifications | OK | — |
| Darja shortage | OK | 19.35 s |
| French shortage | OK | 7.88 s |
| English shortage | OK | 6.34 s |
| Darja stock | OK | 5.78 s |
| French stock | OK | 5.29 s |
| English stock | OK | 4.66 s |
| Verify lot | OK | 4.51 s |
| Cold chain | OK | 9.26 s |
| Ambiguous | OK | 0.21 s |
| Negated transfer | OK | 0.15 s |
| Synthetic rebalancing proposal | OK | 37.22 s |
| No new custody transfer or receipt | OK | — |

## Périmètre

- Interface métier, REST/GraphQL/gRPC, V4, Ollama, MCP, ML, SSE, n8n et vérification d’un certificat local.
- Les requêtes françaises/anglaises explicites sont des consultations en lecture seule; les traces conservent les prédictions du classifieur. La couverture linguistique générale n’est pas démontrée.
- Données synthétiques et propositions de réapprovisionnement sans transfert automatique. Les preuves ERC-1155 historiques viennent de chaînes de test isolées.
- Commitment vérifié sur Anvil; aucune revendication de preuve ZK complète ou de garde physique.
- Voix expérimentale désactivée par défaut : exigence Voice/Text seulement partiellement satisfaite.
- Installation neuve non certifiée : voir le README et les guides de configuration. Secrets, données locales, modèle vocal optionnel et credentials n8n ne sont pas distribués.

## Sources et documentation

- [Rapport JSON mesuré](../../reports/final_acceptance_runtime.json)
- [UML final](../uml/07_final_models_and_week4_sequences.md)
- [Validation Weeks 1–3](00_RELEASE_V4.md) (historique)
- [Intégration Week 4](../week4_integration.md)
- [Acceptation finale](../week4_final_acceptance.md)

## Empreintes SHA-256 de la version contrôlée

- `agent/pharma_darja_v4.py` : `eeaf15d9db85b048640a2c53ab3cb16a1bd392d2447000372f281d0e21b2be4c`
- `backend/tunisovereign_core/models.py` : `07c718b9ebe4c07c8425fdc119b0b025d0c5462dbc5c0e1bcbc4bb9a3d1e5521`
- `backend/tunisovereign_core/pharma_inventory_features.py` : `359db5baf5e7fd80b8420356efa3806f537e161602fe416317b61847521e0150`
- `backend/tunisovereign_core/pharma_inventory_service.py` : `5a4b7d640e24f3ff92f77682620447d54f99f78b7dbc3daec1b9b1e1ab87114f`
- `backend/tunisovereign_core/pharma_week4_api.py` : `252242b2ff4ea406a76f47dd68fb969484621a7955fb5d5361d08b643c3947a1`
- `dashboard/live_pages.py` : `12b6c00c5540001340f7bfbe897f0abacfd6f71ade67034a0cb87a529e9f2933`
- `dashboard/streamlit_command_center.py` : `57f2bc981a1d95ea259a984120bc54ffd8222f05cad8ef06d3e3b48dcd416025`
- `docker-compose.override.yml` : `2d3dcc2878edd9c32339ac8311aea8e2742a83276aeecb84cf3859850cc6bb8f`
- `workflows/pharma_alerts.json` : `98c94e8a03e46eb04e3eb61a2bf840e64a64d14d621b97ce78f0912b19f100e4`
- `scripts/final_acceptance_runtime.py` : `91d22ce6b8e8b12d3a717d2aac8bf23dff8969f1cf5a6a2562a69de715f690e4`
- `reports/final_acceptance_runtime.json` : `cfb10d6d4fc4927a070fd9d218181ee3ac1c2ee4e10459ccd5e3d63bfb6b4d62`

<!-- HISTORICAL ACCEPTANCE HASHES -->
Les empreintes ci-dessus correspondent à la campagne validée avant les corrections de stockage et de frontière n8n. Voir [les contrôles supplémentaires](09_FINAL_REVIEW_CORRECTIONS.md).
