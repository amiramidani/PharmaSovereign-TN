# Corrections de la revue finale — Weeks 1 à 4

La campagne précédente (26/26) et les preuves du bootstrap PostgreSQL isolé restent des résultats historiques mesurés. Les modifications de Compose et des workflows sont validées séparément ; ne pas recalculer les empreintes de l'ancienne campagne comme si celle-ci avait testé le nouveau code.

## Installation et persistance

- Nouveau clone : `bash scripts/bootstrap.sh` après installation de Docker Compose, Git, Python 3 et Ollama, en fonctionnement sur l'hôte. Le script initialise `.env` avec des secrets locaux, construit les images, démarre PostgreSQL/Redis/Anvil/n8n, applique les migrations, importe les données, compile et déploie le ledger local, démarre l'application et contrôle la connectivité. Il refuse un `.env` non créé par ce bootstrap. Le compte n8n et ses credentials restent à configurer une fois. Une installation intégrale indépendante doit encore être exécutée pour être certifiée.
- PostgreSQL utilise `pgdata`. Sur l'installation de démonstration existante, un override **privé** `docker-compose.local-storage.yml` référence exactement le volume déjà monté et déclare celui-ci externe. Ne pas effacer ce fichier ni la ligne COMPOSE_FILE dans `.env`, ne pas le committer. Aucun transfert de données ou remplacement du conteneur DB n'est nécessaire pour cette correction.
- Sous Linux, `docker-compose.linux.yml` mappe `host.docker.internal` via `host-gateway`; le bootstrap sélectionne cet override. Ollama doit écouter sur une interface atteignable depuis le bridge Docker, avec pare-feu restrictif (ne pas exposer le service sur Internet). Sur Mac, le mécanisme Docker Desktop existant est conservé.
- Le script de compilation existant récupère OpenZeppelin épinglé même si l'archive source ne comprend pas le sous-module. Les données, contrats déployés et secrets locaux ne sont pas inclus dans l'archive.

## n8n : entrée et sortie testables

Le workflow d'origine `pharma_alerts.json` est conservé. `pharma_alerts_mail.json` ajoute une sortie mail de démonstration sur un chemin distinct, `/webhook/pharma-alert-mail`, après callback et déduplication en PostgreSQL. `pharma_darja_inbound.json` accepte un POST texte sur `/webhook/pharma-darja-inbound`, avec Header Auth et un JWT Django du demandeur ; il transmet uniquement le texte et l'autorisation à `/api/v1/darja-intent/`. Le RBAC existant reste applicable. Les résultats techniques et les tokens ne sont pas enregistrés dans l'historique des exécutions des trois nouveaux workflows.

### Activation locale

1. Configurer le workflow d'origine et le credential HTTP Header Auth `X-Pharma-Webhook-Key` avec la valeur privée `PHARMA_N8N_SECRET`, puis publier. Si déjà configuré, ne rien changer.
2. Dans n8n local : Settings → n8n API → créer une clé temporaire autorisée à lister, lire, créer et activer des workflows, et créer un credential. Ne pas envoyer cette clé dans un chat, ni la versionner.
3. `python3 scripts/setup_boundary_demo.py` : réutilise les références du credential existant, crée et publie trois workflows distincts, démarre Mailpit, vérifie l'entrée JWT et les refus sans authentification. Ensuite il reconstruit uniquement backend/grpc, choisit la nouvelle route et vérifie une notification fraîche et un email de test. En cas d'échec, la configuration de routage précédente est restaurée. Les résultats réels sont enregistrés dans `reports/final_review_boundary.json` si tous les contrôles passent. Supprimer ensuite la clé API temporaire dans n8n.
4. Si l'API n8n n'est pas disponible, importer les deux JSON manuellement dans trois nouveaux workflows, associer le credential Header Auth existant aux nœuds Webhook et au callback Django du workflow mail ; dans le workflow planifié, créer un credential Custom Auth avec JSON `{"body":{"username":"demo_pharmacist","password":"MOT_DE_PASSE_LOCAL"}}` et l’associer uniquement au nœud de login, publier, puis exécuter `python3 scripts/setup_boundary_demo.py --test-existing`.

Mailpit : http://localhost:8025/. Le port SMTP n'est pas publié, aucun relay n'est configuré, les adresses `.test` sont fictives. Le mail est effectivement créé dans un service séparé de Django ; il n'est pas envoyé à une adresse réelle. Pour une livraison réelle, remplacer le dernier HTTP Request par un nœud Send Email avec un credential SMTP autorisé et des adresses validées. Ne pas utiliser de données patient. L'envoi est best effort, sans garantie de reprise après échec du dernier nœud.

Le workflow `pharma_scheduled_darja.json` planifie une vérification de lot à 07:00 (Tunis), obtient un JWT par login du pharmacien de démonstration limité à son établissement, et transmet une demande Darja fixe en lecture seule. La clé API temporaire sert uniquement à créer le credential chiffré dans n8n ; le mot de passe n’est pas versionné. Un webhook authentifié de test exécute exactement les mêmes nœuds. Le déclenchement du timer réel à 07:00 reste à observer.

Le webhook entrant est une frontière d'intégration générique (pas une intégration Telegram/SMS réelle). Il n'accepte pas d'identifiants de rôle injectés par le client. Un connecteur de messagerie réel doit obtenir une autorisation utilisateur et utiliser des credentials séparés.

## Documentation et historique

La matrice de conformité décrit les quatre Weeks. L'UML final Mermaid reste la référence ; les anciens PNG sont historiques. Exécuter `scripts/export_final_uml.py` dans l'image backend avec la racine montée pour obtenir des PNG/SVG à partir de cette source. Le Track 1 est archivé dans `legacy/` si aucun import actif n'a été détecté. Aucun modèle vocal ni LLM n'est changé par cette correction.

Avant soutenance : vérifier `docker compose ps`, Ollama et le reçu local, puis envoyer une consultation synthétique de démonstration. Garder les services et volumes actuels. Les délais de réapprovisionnement sont documentés, aucun transfert automatique n'est déclenché par la préparation.
