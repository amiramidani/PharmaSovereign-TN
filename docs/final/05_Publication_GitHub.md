# Publication GitHub — procédure manuelle et contrôlée
Ne pas publier de secret ni de données privées. Le dossier de documents est externe au dépôt : le copier depuis Downloads après extraction si tu souhaites l'inclure. Par exemple, depuis le projet déjà ouvert :
```bash
mkdir -p docs/final
cp "$HOME/Downloads/pharma_livraison/01_Rapport_technique_Weeks_1_2_3.md" docs/final/
cp "$HOME/Downloads/pharma_livraison/02_Matrice_conformite.csv" docs/final/
cp "$HOME/Downloads/pharma_livraison/03_Guide_installation_et_passation.md" docs/final/
```
Adapter le chemin si Safari a extrait sous un autre nom. Les rapports PDF et le prompt de reprise peuvent rester hors dépôt.

## 1. Contrôles préalables
```bash
git branch --show-current
git remote get-url portfolio
git status --short
git diff --check
git diff --cached --name-only
```
Attendu : branche week3-agent-blockchain, remote personnel amiramidani/PharmaSovereign-TN ; pas de contenu staged inattendu. Ne pas publier si le remote contient un identifiant/token dans l'URL. Si les mots de passe de démo exposés sont encore actifs, renouveler ces mots de passe via une procédure approuvée dans Django et les partager par canal privé uniquement. Ne jamais réécrire l'historique partagé sans coordination ; la rotation est indispensable même si le secret disparaît du dernier commit.

## 2. Préparer le commit, sans publication
Le bloc ci-dessous sélectionne les chemins observés dans le dernier audit. Examiner les répertoires nouveaux (data/darja, artifacts/darja, reports/darja) avant de les ajouter. Vérifier leur provenance et l'absence de données privées. Si `docs/final` n'a pas été copié, ne pas l'ajouter.
```bash
find artifacts/darja data/darja reports/darja -type f | sort
git add -- .env.example agent/pharma_agent.py agent/pharma_anchor_resume.py agent/pharma_checkpoint.py agent/pharma_mcp_client.py agent/pharma_secure_agent.py agent/pharma_darja_hybrid.py backend/config/urls.py backend/tunisovereign_core/api_rest.py backend/tunisovereign_core/pharma_agent_api.py backend/tunisovereign_core/pharma_darja_api.py backend/tunisovereign_core/pharma_test_blockchain.py backend/tunisovereign_core/test_pharma_darja_api.py backend/tunisovereign_core/test_pharma_grpc_integration.py backend/tunisovereign_core/test_week2_api.py backend/tunisovereign_core/pharma_grpc_trigger.py backend/tunisovereign_core/pharma_transfer_proposal.py backend/tunisovereign_core/test_pharma_business_recheck.py backend/tunisovereign_core/test_pharma_custody_e2e.py backend/tunisovereign_core/test_pharma_transfer_proposal.py grpc_service/server.py scripts/seed_demo.py scripts/test_week1_api.py scripts/test_week1_custody.py scripts/test_week1_security.py scripts/benchmark_pharma_darja_challenge.py scripts/build_pharma_contracts.sh scripts/run_pharma_historical_e2e.py scripts/run_pharma_isolated_ledger_tests.py scripts/run_pharma_safe_regression.py scripts/train_pharma_darja.py scripts/train_pharma_darja_v3.py tests/test_pharma_darja_hybrid.py artifacts/darja data/darja reports/darja docs/week3_custody_e2e.md docs/week3_darja_training.md docs/week3_final_validation.md docs/week3_transfer_proposal.md reports/week3_erc1155_e2e.json
# Seulement si les documents ont été copiés : git add -- docs/final

git diff --cached --check
git diff --cached --stat
git diff --cached --name-only
```
Contrôle ciblé des fichiers staged (n'affiche pas les valeurs) :
```bash
git diff --cached --name-only | grep -E '(^|/)(\.env($|\.local)|.*\.local\.json$|.*\.(pem|key|p12|pfx|dump)$|db\.sqlite3$)' || true
git grep --cached -Il 'PharmaDemo' -- backend agent grpc_service scripts docs README.md || true
```
Aucune sortie attendue. Ce contrôle ne constitue pas un scan exhaustif des secrets ; inspecter aussi `.env.example`, clés/jetons, données et métadonnées de déploiement. Les fichiers de compilation `contracts/out/` sont ignorés et doivent être régénérables ; ne pas faire `git add -f` des métadonnées locales. Ne pas ajouter les fichiers non revus de Week 4. Si erreur, arrêter et corriger avant commit.

## 3. Commit puis push explicite (uniquement après revue et rotation)
```bash
git commit -m "Finalize Weeks 1-3: secure agent, Darja training, ERC1155 tests and release validation"
git log -1 --oneline
git status --short
git push -u portfolio week3-agent-blockchain
```
Ne jamais utiliser force push. Si rejet non-fast-forward, arrêter et analyser les différences sans écraser les branches. Vérifier le hash distant :
```bash
git rev-parse HEAD
git ls-remote --heads portfolio week3-agent-blockchain
```
Les deux hashes doivent correspondre. Envoyer ensuite le lien de la branche à l'équipe : https://github.com/amiramidani/PharmaSovereign-TN/tree/week3-agent-blockchain. Donner également le hash du commit pour figer la base. Le lien ne garantit pas l'accès à un dépôt privé : ajouter les collaborateurs selon les besoins. Les binômes continuent sur leurs propres branches, et fusionnent par PR après revue, sans écraser leurs modifications Week 4.
