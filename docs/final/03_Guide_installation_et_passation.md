# PharmaSovereign-TN — Installation et passation Week 4
Version de passation du 6 décembre 2026. Dépôt personnel : amiramidani/PharmaSovereign-TN, branche week3-agent-blockchain. Le commit final n'est pas encore créé. Ne pas supposer que les fichiers locaux sont déjà sur GitHub.

## A. Sur le Mac actuel (déjà installé)
Ne pas recloner, réinitialiser ou réinstaller. La version des services permanents a déjà été contrôlée.

```bash
cd /chemin/vers/unisovereign-ds2  # seulement si nécessaire
git branch --show-current
docker compose ps
docker compose exec -T backend python backend/manage.py check
```
Les accès locaux sont : backend http://127.0.0.1:8000, GraphQL /graphql/, Streamlit :8501, n8n :5678, gRPC :50051, Anvil métier :8545. PostgreSQL :5432 et Redis :6379 sont internes au projet et exposés en loopback. Ne pas publier ces ports.

## B. Sur le poste d'un binôme (nouveau clone uniquement)
Après le push confirmé, cloner la branche ou mettre à jour un clone propre sans écraser les modifications Week 4. Prérequis : Git, Docker Desktop/Compose, Ollama local et modèle Qwen2.5:3b si l'agent LLM est utilisé. Pour un nouveau clone :

```bash
git clone -b week3-agent-blockchain https://github.com/amiramidani/PharmaSovereign-TN.git
cd PharmaSovereign-TN
cp -n .env.example .env
```
Configurer localement `.env` à partir du modèle, sans partager les valeurs. Renseigner un DJANGO_SECRET_KEY unique, un mot de passe PostgreSQL adapté, GRPC_HMAC_SECRET identique pour simulateur et service, PHARMA_COMMITMENT_SECRET aléatoire (32 octets hexadécimaux), PHARMA_DEMO_PASSWORD (16 caractères minimum, seulement comptes de démonstration). Configurer PostgreSQL/Redis avec leurs noms Docker si utilisés dans les conteneurs, OLLAMA_BASE_URL=http://host.docker.internal:11434 et OLLAMA_MODEL=qwen2.5:3b sur Docker Desktop. Sur Linux, vérifier la résolution de l'hôte ; ne pas supposer que host.docker.internal fonctionne automatiquement. Ne pas utiliser les clés Anvil de développement sur un réseau public. PHARMA_GRPC_AGENT_USERNAME doit référencer le compte AGENT_SERVICE actif, non staff et non superuser. Ne pas mettre de secret réel dans `.env.example`.

```bash
ollama list
# Si absent uniquement : ollama pull qwen2.5:3b
# Si l'image Foundry est absente seulement :
# docker pull ghcr.io/foundry-rs/foundry:latest
bash scripts/build_pharma_contracts.sh
ls -lh contracts/out/PharmaSovereignLedger.sol/PharmaSovereignLedger.json \
       contracts/out/PharmaCustodyToken.sol/PharmaCustodyToken.json
docker compose up -d --build
docker compose exec -T backend python backend/manage.py check
docker compose exec -T backend python backend/manage.py migrate --plan
```
Sur une base **nouvelle et dédiée**, appliquer les migrations (`python backend/manage.py migrate` via `docker compose exec -T backend`) et suivre le README existant pour l'import. Ne jamais exécuter un seed ou une migration non revue sur la base d'un binôme contenant déjà des données. Vérifier la présence des scripts avant de les lancer :

```bash
ls scripts
find data -maxdepth 2 -type f | sort
```
Seed sur une base de démonstration neuve uniquement, avec PHARMA_DEMO_PASSWORD privé configuré : `docker compose exec -T backend python backend/manage.py shell < scripts/seed_demo.py`. Retrouver la commande exacte d'import du CSV depuis le README et les scripts existants ; elle n'a pas été vérifiée dans le clone final. Préserver les UUID canoniques. Lancer le déploiement du Ledger sur une nouvelle chaîne locale seulement si les métadonnées et la chaîne correspondent ; lire `scripts/deploy_pharma_contract.py` et ne jamais supprimer un fichier de déploiement pour forcer la réinitialisation. Le démarrage à froid complet reste une validation à effectuer : ces consignes ne constituent pas une preuve qu'un simple compose up suffit.

## C. Darja : configuration et vérifications
L'hybride reste désactivé par défaut. Le modèle V3 peut être choisi sans remplacer V1 : PHARMA_DARJA_MODEL=V3. L'activation PHARMA_DARJA_HYBRID=1 est expérimentale ; le benchmark hybride complet V3 n'a pas été réalisé. Ne pas l'activer par défaut pour la livraison sans tests API de bout en bout. Ne jamais charger un joblib de provenance inconnue. Les modèles fournis sont générés par les scripts de ce dépôt.

```bash
docker compose exec -T -e PHARMA_DARJA_MODEL=V3 backend python - <<'PY'
from agent.pharma_darja_hybrid import load_model, predict
bundle = load_model()
print(bundle['name'], bundle['sklearn_version'])
for p in ['Fama na9s fel dwa','Ma tna9elch el dwa','9adech ba9i mel dwa']:
    print(p, predict(p, bundle))
PY
```
Benchmark sans entraînement :
```bash
docker compose run --rm --no-deps -T -v "$PWD:/work" --entrypoint python backend /work/scripts/benchmark_pharma_darja_challenge.py
```

## D. Tests sécurisés
Le lanceur impose la base test_tunisovereign_db et interdit les RPC Web3 réels. Ne pas lancer `manage.py test` sans filtre et sans examiner les tests historiques : ils peuvent viser la chaîne métier. Ne pas exécuter plusieurs suites Django concurrentes sur la même base test.
```bash
docker compose run --rm --no-deps -T -v "$PWD:/work:ro" -w /work --entrypoint python backend /work/scripts/run_pharma_safe_regression.py --unit
docker compose run --rm --no-deps -T -v "$PWD:/work:ro" -w /work --entrypoint python backend /work/scripts/run_pharma_safe_regression.py
```
Les tests réels sont isolés. Ports historiques : 18547 (Ledger, chain 31337 distincte avec genesis contrôlé), 18548 (E2E historique, chain 31338), 18546 (garde ERC-1155, chain 31340). Ne pas relancer sur une chaîne existante sans vérifier le nom, le port, la baseline et la procédure du test. Voir scripts/run_pharma_isolated_ledger_tests.py, scripts/run_pharma_historical_e2e.py, docs/week3_custody_e2e.md et test_pharma_custody_e2e.py. N'utiliser aucune chaîne métier pour les snapshots/reverts. Les tests E2E autorisant synthétiquement l'exécution n'autorisent pas un transfert réel.

## E. Contrats d'intégration pour la Week 4
- Auth : JWT et scopes côté serveur. Ne jamais mettre un token administrateur ou un secret dans le frontend ou un workflow partagé.
- `POST /api/v1/darja-intent/` : texte et trace agent ; `POST /api/v1/pharma-agent/` : agent ; `POST /api/v1/batches/scan/` : scan agentique ; GET scan lecture seule. Vérifier serializers et payloads réels avant raccordement, ne pas deviner les champs.
- `/graphql/` : graphes pharmacie/lot/lectures/anomalies/exécutions/reçus. Utiliser DataLoader et filtres du serveur. `/api/v1/anomalies/`, `/api/v1/zk-receipts/` : audit en lecture selon rôle.
- `POST /api/v1/transfer-proposals/`, `POST /api/v1/transfer-proposals/{id}/decision/` : proposition et décision pour examen. Ne pas présenter cette approbation comme un transfert exécuté. Vérifier le type exact de l'identifiant dans les routes.
- `/api/v1/anchor-requests/` : workflow historique de commitment avec approbation, reprise, soumission/monitoring selon les règles serveur. Ne pas tenter de contourner le gate. La proposition administrative n'est pas encore connectée à l'exécution blockchain réelle.
- gRPC : StreamTelemetry et TriggerUrgentAudit, données protobuf. L'identité de service et l'intégrité HMAC sont obligatoires. Les dashboards ne doivent pas réécrire les mesures directement.
- Dashboard : carte des gouvernorats, courbes de télémétrie et anomalies, console Darja, trace de boucle, états d'autorisation/transactions, vérification des reçus. Indiquer l'origine synthétique et les limitations. Ne pas afficher `zk_proof_generated=false` comme une preuve ZK.
- n8n : orchestration externe, notifications et alertes, pas de logique d'autorisation de garde dans n8n. Intégrer SSE/WebSockets ou mécanisme requis au sujet ; vérifier les droits et l'absence de doublons lors d'un retry.

## F. Répartition et rendu
Binôme A : interface, carte, visualisations temps réel, console Darja et trace. Binôme B : vérificateur blockchain, workflows n8n et intégration de frontière. Répartition proposée, à adapter à l'équipe. Tous : scénario de démonstration et vérification des droits, slides, UML mis à jour, vidéo 5–10 minutes, archive finale. Deadline 08/12/2026 23:59 Tunis. Les preuves observées et les limites sont dans le rapport et la matrice. Ne pas confondre ZIP documentaire et archive exécutable demandée par le professeur.
