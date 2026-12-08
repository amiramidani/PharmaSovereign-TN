# Week 3 — validation technique (6 décembre 2026)

## Résultats observés avant le dernier patch de livraison

- Python : 275 tests réussis.
- Django : 284 tests découverts, 282 réussis, 2 ignorés volontairement (124,429 s).
- Ledger isolé : les deux tests ignorés ont réussi (1,621 s), incluant la récupération après interruption et l'absence de double soumission.
- ERC-1155 : un test E2E distinct réussi sur Anvil 31340, token 193, bloc 9, 102232 gas. Le solde source devient 0 et le solde destination 1. La preuve observée est dans `reports/week3_erc1155_e2e.json`.
- Total des résultats ci-dessus : 560 tests réussis. Ce n'est pas le total exhaustif de toutes les suites du dépôt : le module historique `test_pharma_end_to_end` n'a pas été réexécuté dans cette campagne. Les tests Solidity historiques ne sont pas inclus dans ce total.
- Base de test : `test_tunisovereign_db`. Les tests Ledger ont utilisé une chaîne locale distincte du service métier, vérifiée par son genesis.
- 109500 observations d'inventaire synthétique importées et réimportées sans duplication lors des tests de bootstrap.

## Darja : modèles expérimentaux

Corpus synthétique : 1008 exemples initiaux + 280 supplémentaires en entraînement, 84 validation, 84 développement. Total 1456. Deux classifieurs comparés ; régression logistique TF-IDF retenue.

| Jeu | Parser | V1 | V3 |
| --- | ---: | ---: | ---: |
| Challenge synthétique de 120 phrases, accuracy | 40,83 % | 75,83 % | 78,33 % |
| Challenge de 120 phrases, F1 macro | 37,79 % | 70,88 % | 75,21 % |
| Challenge, faux transferts | 6 | 1 | 1 |
| Développement de 84 phrases, accuracy | — | 55,95 % | 64,29 % |

Les familles de formulations synthétiques ne sont pas des données authentiques annotées par des professionnels. Le challenge et le jeu de développement étaient déjà connus : ni l'un ni l'autre ne constitue un test aveugle. Sur les 28 phrases du benchmark Qwen, l'hybride V2 avec V1 a atteint 21,43 % d'accuracy, zéro faux transfert observé. L'abstention est importante. Les modèles ne garantissent pas la compréhension de la Darja générale. Qwen n'a pas été fine-tuné.

Le mode par défaut reste inchangé. Pour une démonstration contrôlée, `PHARMA_DARJA_HYBRID=1` et `PHARMA_DARJA_MODEL=V3` sélectionnent le classifieur candidat conjointement avec Ollama ; V1 demeure disponible. Une sélection invalide ou un modèle manquant provoque une erreur au lieu de charger un autre fichier. Les fichiers joblib doivent provenir exclusivement des scripts de formation locaux et d'une source de confiance. Les résultats de classification seuls ne représentent pas les performances du système hybride V3 complet.

## Reproduction et limites

- `bash scripts/build_pharma_contracts.sh` compile les contrats avec Solidity 0.8.24 et OpenZeppelin 5.1.0 (commit épinglé), sans déployer ni remplacer les artefacts existants. L'image Foundry utilisée reste `latest`, donc pas une reproductibilité bit à bit garantie.
- `scripts/run_pharma_safe_regression.py` protège la chaîne métier en bloquant Web3 HTTP ; `--unit` lance Python, `--week1-custody` et `--week1-security` lancent les suites historiques adaptées.
- Le chemin de transfert métier reste volontairement fermé si les preuves vérifiées de provenance, d'authenticité, de quantité et de chaîne du froid manquent. Les demandes peuvent être enregistrées et examinées, mais la création de transfert effectif depuis REST n'est pas opérationnelle. Le test ERC-1155 réalise la garde numérique d'un lot synthétique dans un environnement de test ; il ne transfère ni stock physique ni médicaments réels.
- Le commitment SHA-256 salé ne constitue pas une preuve ZK complète. Ne pas présenter le système comme un dispositif certifié.
- La compilation ERC-1155 a émis des avertissements sur `nonReentrant` et l'ordre des événements par rapport aux appels externes. Le contrat n'a pas été audité pour la production. Aucune modification Solidity après le test n'est incluse dans ce patch.
- Le RPC local nécessite TLS avant exposition publique. Le déclenchement gRPC n'analyse pas automatiquement toutes les anomalies d'un flux : il est borné par lot et par requête.
- Week 4 (dashboard, n8n, soumission) reste en dehors de cette intervention.
