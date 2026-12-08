# Installation et livraison technique finale — PharmaSovereign-TN

Version texte, Weeks 1 à 4. Consulter [la validation locale](07_FINAL_ACCEPTANCE.md), [l’UML final](../uml/07_final_models_and_week4_sequences.md) et [les résultats d’initialisation isolée](../../reports/fresh_bootstrap_smoke.json). Les documents antérieurs décrivent des étapes historiques.

## 1. Préparer une installation neuve uniquement

Prérequis : Docker Desktop avec Compose, Git, Python 3 sur l’hôte, Ollama local, connexion Internet initiale pour les dépendances. Les modèles ML et Darja versionnés sont déjà entraînés. Les fichiers de données sont synthétiques. Ne pas appliquer ces commandes de démarrage à une instance existante pour remplacer ses données. Les ports locaux doivent être libres. Ne pas exécuter deux piles sur les mêmes ports.

Cloner la branche finale `week1-4-integration`, ou extraire l’archive source. Dans le clone Git, récupérer également la dépendance Solidity avec `git submodule update --init --recursive`. L’archive Git seule ne contient pas les sous-modules ; le script de compilation récupère sa propre dépendance OpenZeppelin épinglée.

Dans le dossier racine, créer une configuration privée **seulement si .env n'existe pas** :

```bash
python3 - <<'ENV'
from pathlib import Path
import os, secrets
p = Path('.env')
assert not p.exists(), 'Existing .env: preserve it'
s = Path('.env.example').read_text().splitlines()
v = {k:secrets.token_hex(32) for k in ('DJANGO_SECRET_KEY','PHARMA_COMMITMENT_SECRET','GRPC_HMAC_SECRET','PHARMA_N8N_SECRET','PHARMA_DEMO_PASSWORD')}
v.update(POSTGRES_PASSWORD=secrets.token_hex(24), POSTGRES_HOST='db', REDIS_URL='redis://redis:6379/0', WEB3_RPC_URL='http://anvil-blockchain:8545', OLLAMA_BASE_URL='http://host.docker.internal:11434', OLLAMA_MODEL='qwen2.5:3b', PHARMA_GRPC_AGENT_USERNAME='demo_agent', PHARMA_DARJA_HYBRID='1', PHARMA_DARJA_MODEL='V4', PHARMA_PERSIST_GENERAL_GRAPH='1', PHARMA_N8N_ENABLED='0', PHARMA_VOICE_LOCAL_ENABLED='0', PHARMA_VOICE_GROQ_ENABLED='0', GROQ_API_KEY='')
s = [line for line in s if line.split('=',1)[0] not in v]
p.write_text('\n'.join(s + [k+'='+value for k,value in v.items()])+'\n')
os.chmod(p,0o600)
print('Private .env created; do not share it')
ENV
ollama pull qwen2.5:3b
docker compose config --quiet
docker compose build backend grpc-service dashboard
docker compose up -d db redis anvil-blockchain n8n-boundary
```

Démarrer Ollama sur l'hôte si nécessaire. `host.docker.internal` est la configuration Docker Desktop utilisée sur Mac ; sous Linux, vérifier la résolution et la connectivité sans exposer Ollama publiquement. Attendre que PostgreSQL soit prêt (`docker compose exec db pg_isready`).

```bash
docker compose run --rm --no-deps -T backend python backend/manage.py migrate --noinput
docker compose run --rm --no-deps -T backend python backend/manage.py shell < scripts/seed_demo.py
docker compose run --rm --no-deps -T backend python backend/manage.py shell < scripts/import_inventory.py
```

Attendus : 4 comptes de démonstration, 5 établissements, 5 lots, 30 GTIN et 109 500 observations. Le mot de passe privé de démonstration est la valeur `PHARMA_DEMO_PASSWORD` dans `.env` ; ne jamais la transmettre. Les comptes préexistants ne sont pas écrasés par le seed.

## 2. Contrat local et démarrage

Sur la **nouvelle chaîne Anvil locale** uniquement :

```bash
docker compose pull anvil-blockchain
bash scripts/build_pharma_contracts.sh
mkdir -p contracts/deployments
docker compose run --rm --no-deps -T \
  -v "$PWD/contracts/deployments:/app/contracts/deployments:rw" \
  --entrypoint python backend scripts/deploy_pharma_contract.py
docker compose up -d backend grpc-service dashboard
docker compose exec -T backend python backend/manage.py check
```

Le script de déploiement vérifie la chaîne 31337 et les artefacts. Il ne faut jamais copier les métadonnées privées d’une chaîne existante ou remplacer son artefact. Le mécanisme opérationnel est le commitment cryptographique local. Les expériences ERC-1155 renforcées sont documentées séparément. Les comptes Anvil sont publics et exclusivement destinés aux tests locaux.

Interface : http://localhost:8501/ ; REST : http://localhost:8000/ ; GraphQL : /graphql/ ; n8n : http://localhost:5678/ (Chrome recommandé). Se connecter avec `demo_admin` et le mot de passe de démonstration choisi localement. Le simulateur gRPC se lance après démarrage :

```bash
docker compose run --rm --no-deps -T -e GRPC_TARGET=grpc-service:50051 backend python simulator/tunisian_simulator.py
```

## 3. Activer les alertes n8n

Créer un compte local, importer `workflows/pharma_alerts.json`, vérifier le chemin `pharma-alert`, créer un credential Header Auth avec le nom d’en-tête `X-Pharma-Webhook-Key` et la valeur privée `PHARMA_N8N_SECRET`. Sélectionner le même credential dans les deux nœuds HTTP puis publier le workflow. Dans `.env`, passer `PHARMA_N8N_ENABLED=1`, puis recréer **seulement** backend et grpc-service (pas PostgreSQL ni Anvil). Le volume `pharma_n8n_data` conserve le compte et le workflow ; ne jamais exporter la base privée n8n. L’inbox déduplique les alertes. Envoi sortant best effort, sans relance durable.

## 4. Démonstration

Dans l’assistant, choisir le mode synthétique et la référence 30/12/2025. Essayer `Fama na9s fel dwa fi Tunis?`, `Pénuries de médicaments à Tunis`, `Medicine shortages in Tunis`, `Thabetli stock GTIN 00000009000018 fi Sfax`. Les demandes ambiguës et de transfert ne sont pas exécutées automatiquement. Pour la blockchain, le reçu de la machine de développement n’est pas transférable à une nouvelle chaîne : réaliser d’abord une consultation synthétique éligible, puis `docker compose exec -T backend python - < scripts/anchor_synthetic_consultation.py`. Si le précontrôle est READY, l’option explicite `--anchor` ancre un certificat de démonstration, sans transfert de médicament. Le vérifier dans le dashboard.

## 5. Validation et limites

26/26 contrôles locaux de la campagne d’acceptation, plus 20 tests de routage et 28 tests Django ciblés lors de la dernière correction. Le rapport de bootstrap isolé vérifie une base PostgreSQL neuve avec l’image applicative déjà construite, pas un clonage et une installation intégrale de tous les services. La couverture linguistique générale et les performances hors machine testée ne sont pas certifiées. La voix Darja reste expérimentale, désactivée par défaut (exigence Voice/Text partiellement couverte) ; voir `docs/week4_voice_performance_ux.md` pour l’expérimentation locale, sans Groq. Pas de preuve ZK complète ni de preuve d’authenticité physique. Données, prévisions et redistribution synthétiques, décision humaine obligatoire.

Ne pas employer `docker compose down -v`, ni supprimer/recréer le conteneur PostgreSQL actif sans sauvegarde et vérification de son stockage. Le Compose de la version actuelle ne déclare pas de volume nommé pour PostgreSQL ; conserver son conteneur/volume et organiser une sauvegarde indépendante avant toute migration de stockage. Anvil et n8n ont des volumes nommés. Les clés privées, `.env`, bases locales, modèles vocaux téléchargés et métadonnées de déploiement locales ne font pas partie de l’archive source.

<!-- FINAL REVIEW UPDATE -->
## Mise à jour finale : stockage et installation

Sur une installation neuve, utiliser `bash scripts/bootstrap.sh` depuis le projet. PostgreSQL dispose désormais d’un volume nommé `pgdata`. Sur la machine de démonstration historique, un override privé réutilise le volume Docker existant sans transfert des données. Ne pas supprimer cet override ni `.env`. La section précédente sur le volume anonyme est historique. Sur Linux, le bootstrap sélectionne `docker-compose.linux.yml` pour le mapping host-gateway; Ollama doit être joignable depuis Docker sans exposition publique. Les étapes n8n complémentaires sont dans [09_FINAL_REVIEW_CORRECTIONS.md](09_FINAL_REVIEW_CORRECTIONS.md).
