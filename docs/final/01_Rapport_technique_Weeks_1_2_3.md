# PharmaSovereign-TN — Rapport technique Weeks 1–3
Amira Midani | 6 décembre 2026 | Version de passation avant commit.

## 01 | Synthèse exécutive

PharmaSovereign-TN — DS2, Track 2. ISG Tunis, 3e année Licence Business Computing, année universitaire 2026–2027. Responsable de la finalisation Weeks 1–3 : Amira Midani. État arrêté au 6 décembre 2026, avant commit de la livraison.

Objectif : un prototype souverain de surveillance pharmaceutique reliant données de lots, chaîne du froid, prévision des pénuries, agent LangGraph, MCP et registre blockchain. Les données de démonstration sont synthétiques ; les établissements représentés ne constituent pas des partenaires réels.

Verdict : socle technique stabilisé et transmissible à l'équipe Week 4. Le système permanent a été reconstruit et contrôlé. Les parcours réels de transfert pharmaceutique restent bloqués ; la démonstration ERC-1155 et les autorisations simulées sont confinées aux tests. La conformité intégrale n'est donc pas acquise.

Sources et périmètre : sujet officiel DS2 de Chaouki Bayoudhi (pages imprimées 7–8, 12–15, 17–21), instantané de sources W3.9.2, exports W3.12–14, scripts de correction W3.11–19 et résultats du terminal transmis. Le dépôt final n'a pas été intégralement récupéré après les modifications locales. Les résultats cités sont observés dans les journaux fournis, non réexécutés sur le Mac par l'auteur de ce dossier. Les numéros de ligne du code final ne sont pas certifiés. La matrice jointe est une revue ciblée, non une attestation exhaustive de conformité.

Échéance officielle : mardi 8 décembre 2026, 23 h 59 (Tunis). Soutenances 9–11 décembre. La Week 4, la présentation commune et la vidéo sont à finaliser en équipe.

| Indicateur | Résultat observé |
| --- | --- |
| Services permanents | 7 actifs |
| Django system check | 0 problème |
| Campagnes de tests Python | 275 puis 3 nouveaux cas |
| Django et intégration | 294 réussites cumulées |
| Darja V3 (audit synthétique) | 94/120 ; F1 macro 75,21 % |

## 02 | Week 1 — Fondations et sécurité

Architecture : Python 3.12 dans Docker, Django 6, PostgreSQL 16 et Redis. Le modèle StakeholderUser étend AbstractUser. Les quatre rôles sont PHARMACIST, REGIONAL_AUDITOR, NATIONAL_ADMIN, AGENT_SERVICE. Les permissions limitent le pharmacien à sa pharmacie, l'auditeur à sa zone et à la lecture, et protègent les actions administratives. L'inscription publique ne confère pas de rôle privilégié. JWT authentifie les requêtes, mais l'autorisation métier reste contrôlée côté serveur.

Modèles principaux : PharmacyNode, MedicineBatch (GTIN/lot, péremption, détenteur), ColdChainReading, CustodyTransfer, AnomalyAndForecastEvent, AgentLoopExecution, OnChainZKReceipt, MedicineInventorySnapshot, CustodyAnchorRequest et audit administratif. Les migrations, contraintes et index sont vérifiés sur les sources disponibles, mais l'identité exacte avec l'UML final reste à contrôler.

REST : saisie/consultation de lots, contrôle GS1, anomalies, reçus et historique de garde. Le GET scan reste en lecture ; POST scan déclenche désormais le graphe agentique avec une intention structurée. La création directe d'un CustodyTransfer est interdite (403), y compris pour l'administrateur. Les modifications directes du détenteur et la suppression de l'historique sont empêchées.

GraphQL : relations imbriquées pharmacie → lot → lecture/anomalie → exécution → reçu. DataLoader regroupe les accès. Un test démontre une requête SQL pour le chargement d'anomalies de 1 lot ou de 12 lots ; ce résultat concerne ce DataLoader et non toutes les requêtes GraphQL.

gRPC : StreamTelemetry transporte le flux de températures au format protobuf, avec HMAC, vérification du lot et du gouvernorat, rejet des valeurs non finies et messages hors ordre. Les écritures sont verrouillées par lot ; la répétition identique ne duplique pas les lectures. TriggerUrgentAudit est un RPC unaire authentifié, réservé à l'administrateur, associé à un événement existant. Le transport local n'utilise pas TLS ; ne pas exposer le port publiquement.

Fichiers : backend/tunisovereign_core/{models,auth_api,permissions,api_rest,schema_graphql}.py ; grpc_service/server.py ; protos/tunisovereign.proto ; test_week2_api.py, test_pharma_graphql.py, test_pharma_registration_security.py, test_pharma_grpc_integration.py.

Preuves : 180 lectures sur trois lots, événements ML persistés, HMAC altéré rejeté, replay idempotent, contrôle JWT/REST/GraphQL et isolation des droits. Les scripts historiques de sécurité sont maintenant des wrappers vers la base de test.

## 03 | Week 2 — Données, ML et MCP

Le seed établit cinq identités de pharmacie cohérentes avec les UUID du CSV : PCT Tunis, Charles Nicolle, Hédi Chaker, Jendouba et Tataouine. L'import testé porte sur 109 500 observations d'inventaire, sans duplication lors d'un nouvel import. Les données sont explicitement synthétiques ; les mesures ne sont pas des statistiques officielles PCT. Le seed conserve les comptes existants.

Détection : seuil thermique 2–8 °C, rolling Z-score, Isolation Forest et combinaison de règles et de ML. L'Isolation Forest mesure le caractère atypique d'une observation, pas une probabilité d'authenticité. Les features sont calculées à partir du passé du même lot ; les tests contrôlent dimensions, indépendance, absence de valeurs futures et capteurs bloqués. Prévisions thermiques à partir de fenêtres consécutives de cinq minutes. La règle stricte hors 2–8 °C est un choix conservateur ; elle diffère du seuil critique indicatif du sujet (> 8,5 °C pendant > 30 min). Le déclenchement du parcours de diversion géographique complet reste à démontrer.

Inventaire : stock initial + entrées − sorties = stock final. Variables retardées et moyennes glissantes évitent la fuite de la cible. Prévision de demande et déficit estimé ; une donnée manquante n'est pas un stock nul. Les snapshots sont agrégés par produit et pharmacie, et ne prouvent pas la quantité physique d'un lot spécifique. Le plan de redistribution respecte le stock de sécurité, les donneurs autorisés et la couverture disponible ; il demeure simulé.

MCP : serveur FastMCP et client stdio JSON-RPC. La ressource pct://medicines/critical-shortages et les outils de contexte stock, lot et chaîne du froid alimentent l'agent. Deux ressources et cinq outils sont recensés dans les travaux antérieurs ; contrôler les noms finaux en relisant le serveur. Le client limite le périmètre aux nœuds autorisés, y compris dans le sous-processus.

Skills spécifiques au Track 2 : GS1BarcodeAndLotVerifierSkill, ColdChainThermalDriftSkill, ZKBatchCustodyProverSkill. Les tests contrôlent identité, format, dérive, données insuffisantes et intégrité des commitments. Une identité GS1 valide n'est pas une certification d'origine.

Fichiers : backend/tunisovereign_core/{pharma_service,ml_anomaly,pharma_features,pharma_forecasting,pharma_inventory_features,pharma_inventory_service,pharma_shortage}.py ; mcp_server/pct_inventory_mcp.py ; agent/skills/pharma_skills.py ; agent/pharma_rebalancing*.py.

Les métriques d'anomalie, courbes et prévisions exactes doivent être récupérées des rapports ML originaux : le dernier journal ne contient pas leurs valeurs. Ne pas inventer une précision ou un F1 à partir du seul succès des tests.

## 04 | Week 3 — Agent, contrôle et persistance

Le moteur agentique utilise un StateGraph typé avec routage conditionnel. Les sources étudiées montrent des chemins pour stock, pénurie, chaîne du froid, lot, demande de transfert et clarification. L'intake peut provenir de texte Darja, d'un scan GS1 structuré ou d'un événement gRPC. Ollama Qwen2.5:3b produit une intention structurée, puis le contexte MCP, les Skills et les règles métier complètent la décision. Les réponses structurées sont contrôlées : le modèle n'est pas autorisé à déclencher librement une transaction.

W3.10 : désactivation des transferts directs REST. W3.11 : service agent commun pour Darja et scan, déclenchement sur anomalie gRPC après persistance, vérification d'une identité AGENT_SERVICE. Les événements et traces sont reliés. Un replay de télémétrie ne crée pas une nouvelle exécution ; le traitement gRPC est borné à trois lots par flux et le premier événement par lot. Une panne MCP conserve la télémétrie ; la stratégie de réessai des exécutions échouées doit encore être clarifiée.

W3.12 : verrou consultatif PostgreSQL par thread de checkpoint ; reprise du graphe d'approbation, relecture de l'état courant et des droits. Réévaluation de preuves métier incohérentes, avec au maximum deux tentatives. Le graphe d'approbation est persisté ; la persistance généralisée à toutes les conversations du graphe de consultation n'a pas été démontrée.

W3.18 : une proposition administrative est enregistrée dans la trace AgentLoopExecution, sans migration et sans créer un faux historique de garde. POST /api/v1/transfer-proposals/ crée la proposition ; POST /api/v1/transfer-proposals/{id}/decision/ permet la décision administrative. L'approbation signifie « pour examen » et non « exécution autorisée ». Les sept tests couvrent création, décision, rejet, changement de détenteur, conflit de destination, révocation et injection de champs/données synthétiques.

Le chemin d'ancrage existant distingue PENDING, APPROVED, SUBMITTED, ANCHORED, REJECTED et ERROR. Il préserve le commitment, réserve la soumission avant l'effet externe, persiste le hash, puis réconcilie le reçu. Une panne après diffusion n'entraîne pas une nouvelle diffusion : l'événement blockchain permet la récupération. La proposition nouvellement créée n'est pas reliée de bout en bout à ce chemin ; c'est une limitation majeure par rapport au Track 2.

Fichiers : agent/pharma_agent.py, pharma_secure_agent.py, pharma_policy.py, pharma_checkpoint.py, pharma_anchor_resume.py ; backend/tunisovereign_core/pharma_agent_api.py, pharma_darja_api.py, pharma_grpc_trigger.py, pharma_transfer_proposal.py, pharma_anchor_service.py, pharma_anchor_executor.py, pharma_execution_evidence.py, pharma_receipt_service.py, pharma_recovery_service.py.

## 05 | Darja — Entraînement supervisé et évaluation

V0 : parser déterministe, basé sur des règles, lexiques et expressions régulières. Qwen2.5:3b est un modèle préentraîné généraliste exécuté localement via Ollama ; il n'a pas été fine-tuné par l'équipe. V1 : entraînement supervisé réel d'un classifieur TF-IDF caractères 2–5 et mots 1–2, régression logistique sélectionnée contre Complement Naive Bayes sur validation. V3 : 70 nouvelles familles de formulations, 280 exemples supplémentaires, soit 1 456 exemples au total (1 288 train, 84 validation, 84 développement ; 252 familles). Corpus synthétique, spécialisé en intentions pharmaceutiques, non annoté indépendamment par des locuteurs. Les familles initiales train/validation/test sont séparées.

Sept intentions : CHECK_STOCK, CHECK_SHORTAGE, CHECK_COLD_CHAIN, VERIFY_BATCH, REQUEST_TRANSFER, AMBIGUOUS, UNKNOWN. Le module hybride vérifie aussi GTIN, lots, quantités et régions, et refuse les demandes incohérentes. V2 permet un repli supervisé conservateur pour certaines consultations. Les modèles V1 et V3 sont disponibles localement ; V3 se charge réellement dans le backend permanent (scikit-learn 1.9.1). Le mode hybride est optionnel, non activé par défaut ; sélectionner V3 ne signifie pas activer l'hybride. V3 seul ne doit pas prendre de décisions de transfert.

Jeu de développement de 84 phrases déjà consulté : V1 55,95 % et F1 55,66 %, V3 64,29 % et F1 62,95 %. Les deux ont trois faux transferts. Benchmark Qwen réel sur 28 phrases : parser 32,14 %, V1 53,57 %, Qwen 32,14 %, hybride V1 17,86 %, hybride V2 21,43 % ; faux transferts respectifs 2, 1, 5, 0, 0. Le mode hybride est trop conservateur (24/28 AMBIGUOUS en V2) ; il ne faut pas présenter la performance du classifieur V3 comme celle du système hybride.

Audit de 120 phrases : pas de recouvrement exact ou de features normalisées détecté avec l'entraînement. Ce corpus était déjà utilisé au premier audit : ce n'est ni un test aveugle ni une validation humaine indépendante. Le gain de 37,5 points face au parser est constaté, pas une garantie de généralisation. V3 : 21/24 Arabizi, 18/24 Darja arabe, 17/23 Darja latine, 16/18 mixte, 11/13 français, 11/18 anglais. Évaluer ensuite un corpus rédigé et annoté à l'aveugle par plusieurs Tunisiens ; mesurer aussi extraction d'entités, clarification, couverture, temps de réponse et faux transferts. Ne pas réutiliser ce jeu pour régler les seuils puis annoncer une validation indépendante.

| Audit 120 | Accuracy | F1 macro | Faux transferts |
| --- | --- | --- | --- |
| Parser | 40,83 % | 37,79 % | 6 |
| V1 | 75,83 % | 70,88 % | 1 |
| V3 | 78,33 % | 75,21 % | 1 |

## 06 | Blockchain — Preuves et limites

Deux contrats : PharmaSovereignLedger ancre un commitment et émet un certificat ERC-1155 ; PharmaCustodyToken représente séparément la garde numérique du lot (une unité indivisible par lot). Le rôle d'administration, le rôle de garde et le rôle de liaison de commitment sont distincts. Les pharmacies doivent être autorisées ; le commitment doit être ancré, lié au lot et aux deux parties et non consommé. Les transferts ERC-1155 directs sont interdits.

Le commitment est un SHA-256 salé sur un témoin structuré ; l'ouverture est vérifiable côté Python. La spécification p. 15 accepte une approche par commitment cryptographique, mais le hash seul ne démontre pas l'authenticité pharmaceutique ni une propriété ZK au sens d'un circuit prouvé. Aucun circuit Circom/SnarkJS n'est attesté ; zk_proof_generated=false. Ne pas employer « preuve ZK générée » pour les résultats.

W3.13 : test E2E synthétique sur Anvil 31340 et PostgreSQL de test : approbation réelle, ancrage, liaison du commitment, transfert ERC-1155, vérification d'événement/reçu, mise à jour du détenteur de test. Source 1 → 0, destination 0 → 1, commitment consommé. La transaction de garde a été minée au bloc 9 ; 102 232 gas, token 193. Hash : 0xeabad086d3d53e9f15ad4b83e557598b8e566fa158c621372ab9f147b3961d99. Preuve conservée dans reports/week3_erc1155_e2e.json.

Autres tests isolés : deux sur une chaîne 31337 distincte (genesis et port contrôlés), deux sur 31338 avec baseline synthétique et autorisation métier mockée exclusivement pour les tests. Les reçus persistent dans PostgreSQL, les transactions sont récupérables après interruption, les répétitions ne rediffusent pas. Ces états de test sont restaurés, pas des transactions sur la chaîne métier.

La barrière réelle refuse l'exécution tant que quantité du lot, authenticité, provenance et historique thermique ne sont pas suffisamment vérifiés. Il ne faut jamais la désactiver pour une soutenance. La garde réelle, les pièces authentiques et le chemin agent → proposition → transfert blockchain métier restent partiels.

Compilation : Solidity 0.8.24, OpenZeppelin v5.1.0 ; le contrat de garde a compilé. Les quatre avertissements Foundry concernent l'ordre de nonReentrant et des événements après des callbacks externes. Examiner les invariants et retester sur chaîne isolée avant toute modification. scripts/build_pharma_contracts.sh fixe le compilateur et le commit OpenZeppelin mais l'image Foundry latest et un démarrage depuis un clone propre n'ont pas été validés. Ne pas remplacer les artefacts d'un contrat déjà déployé sans procédure de migration.

## 07 | Campagnes de tests et état de livraison

Les résultats ci-dessous sont des exécutions réussies cumulées dans les campagnes documentées. Les tests historiques relancés et les scripts de bootstrap/sécurité ne sont pas additionnés une seconde fois. Des classes importées peuvent être collectées sous plusieurs noms ; le chiffre ne certifie pas 572 assertions ou tests logiquement uniques.

Les deux erreurs initiales de la campagne Django correspondaient au blocage volontaire des RPC Web3 par le lanceur de régression. Après correction, 282 réussites et deux skips, puis les deux tests réels ont réussi sur une chaîne isolée. Les deux autres E2E historiques ont été exécutés sur 31338. Aucun échec restant dans les campagnes citées. La dernière révision a reçu des tests ciblés et un smoke check ; une exécution intégrale sur le commit final et un démarrage à froid restent à faire pour attester la reproductibilité.

Dernier contrôle : 7 services Up (backend, grpc-service, db, redis, anvil-blockchain, dashboard, n8n-boundary) ; Django check sans erreur ; sept URL résolues ; connexion gRPC prête ; chargement V3 et trois prédictions correctes. Résoudre une URL n'est pas tester une requête HTTP. Dashboard/n8n actifs ne signifie pas Week 4 terminée.

Git : branche week3-agent-blockchain, base 4c38270, modifications locales non commitées, git diff --check sans erreur. .env privé non suivi ; ancien mot de passe retiré des fichiers suivis concernés. Les anciens secrets présents dans l'historique doivent être renouvelés, et les autres secrets éventuels vérifiés avant publication. Ne pas inclure .env, clés, dumps, déploiements locaux ou données privées.

Preuves à conserver : Pharma_Final_Test_Results.txt (Python et benchmarks, ancienne campagne Django), Pharma_Django_Final_V2.txt, Pharma_Ledger_Final_Tests.txt, Pharma_Final_Release_Check.txt, rapport JSON ERC-1155, résultats W3.17–19 du terminal. Le dernier audit n'inclut pas une nouvelle exécution Forge de toute la suite Solidity.

| Campagne | Réussites | Remarque |
| --- | --- | --- |
| Python | 275 + 3 | Ajouts de sélection V3 |
| Django sécurisé | 282 | 2 skips rejoués isolément |
| Ledger isolé | 2 | Ancrage et récupération |
| Custody E2E | 1 | Chaîne 31340 |
| Propositions | 7 | Nouveaux tests |
| E2E historique | 2 | Chaîne 31338 |
| Total cumulé | 572 | Hors répétitions connues |

## 08 | Conformité, barème et priorités

Barème officiel p. 20 : backend multiprotocole 3,5 ; modèles/UML/JWT 2,5 ; simulation/ML 2 ; LangGraph/MCP/Skills 4 ; blockchain/confidentialité 1,5 ; dashboard/automatisation/Docker 1,5 ; oral individuel 5. Il n'est pas possible de déterminer la note exacte sans évaluer la version finale complète ni la prestation individuelle.

Estimation de préparation (non prédiction de note) : backend 2,75–3,5/3,5 ; modèles/UML/JWT 1,5–2,25/2,5 ; simulation/ML 1,25–2/2 ; agent 2,5–3,5/4 ; blockchain 0,75–1,25/1,5. Soit environ 8,75–12,5 sur les 13,5 points techniques de ces cinq blocs, sous réserve de preuves en soutenance. Les 6,5 points restants ne sont pas estimés : Week 4/Docker et oral. Ce n'est ni une note attribuée ni une garantie.

P0 avant partage : rotation des identifiants anciennement exposés, contrôle de la liste staged et des fichiers secrets, vérifier le dépôt distant personnel et conserver les résultats. Documenter les limites du modèle et de la blockchain. Ne jamais présenter des simulations comme des données réelles.

P1 avant rendu : actualiser UML de classes/séquence à partir du code final, compléter les métriques ML et captures, tester installation dans un environnement vierge sans toucher à l'installation métier. Contrôler la démonstration Darja textuelle et l'intégration MCP réelle ; vérifier les cas de diversion et le déclenchement de la redistribution dans le graphe. Week 4 : carte, séries temporelles, trace agent, vérification de reçus, n8n, SSE/WebSockets selon sujet, vidéo et slides.

P2 amélioration scientifique : validation Darja humaine indépendante, mesure de couverture et latence, correctifs pour les entités et négations, vérification complète des preuves de provenance/quantité et cycle de garde numérique. Audit Solidity des avertissements, versions d'images figées, TLS et gestion des secrets pour tout déploiement au-delà du local.

La matrice CSV jointe sépare ce qui est vérifié, partiel, non vérifiable et hors périmètre. Les exigences des pages 12–15 doivent être adaptées au domaine Track 2 et non reprises littéralement des exemples d'agriculture.

## 09 | Passation et défense individuelle

La Week 4 doit utiliser les API, et non reproduire la logique métier dans le dashboard ou n8n. Une alerte n8n ne doit pas modifier le détenteur ni envoyer de transaction sans le service d'autorisation. Le dashboard affiche le statut de la proposition distinct du statut de l'ancrage et distingue les données synthétiques des données réelles.

Ordre de démonstration conseillé : architecture et connexion JWT ; flux télémétrie → anomalie persistée → trace agent ; consultation Darja avec lot ou région ; scan valide et scan interdit ; vérification de l'isolation des rôles ; proposition administrative et blocage réel en l'absence de preuves ; test blockchain isolé avec reçu et transfert ERC-1155 ; dashboard et alertes n8n. Pour la vidéo montrer les commandes réelles, ne pas inventer d'alerte ou de transaction. Les démonstrations destructives ne doivent jamais viser la chaîne ou la base métier.

Questions à préparer : Pourquoi trois protocoles ? REST pour commandes/ressources, GraphQL pour lectures imbriquées ciblées et gRPC pour flux binaires. Pourquoi un agent cyclique ? Contexte, vérification, correction bornée et reprise. Pourquoi checkpoint PostgreSQL ? Continuité et persistance, différente de l'historique métier. Pourquoi HMAC ? Intégrité/authenticité du message partagé, pas TLS. Pourquoi un hash salé ? Engagement privé et détection de modification, pas preuve ZK. Pourquoi ERC-1155 ? Un contrat gère des identifiants multiples, ici un token de garde par lot. Pourquoi pas de transfert réel ? Absence de preuves fiables et séparation des responsabilités. Darja : vrai entraînement supervisé, pas fine-tuning de Qwen ; métriques sur corpus synthétiques, limites explicites. Isolation Forest : repère l'inhabituel, doit être couplé aux règles cliniques. Pourquoi pas n8n au cœur ? Le moteur agent et l'ingestion restent sous contrôle Django ; n8n orchestre les événements de frontière.

Livrables officiels p. 21 : archive unique du code exécutable avec stubs gRPC, GraphQL, agent, MCP, Skills, Solidity, simulateur, dashboard et Compose ; présentation .pptx ET .pdf, UML de classes et de séquence, architecture, matrices comparatives, captures et métriques ; vidéo .mp4 de 5–10 minutes. Adresse : homework.isg@gmail.com. Objet au format [DS22026-2027-Track#2]PharmaSovereign-TN-[Section]-[GroupNumber&Members] (renseigner section et groupe réels). Ce dossier de passation n'est pas à lui seul l'archive finale du professeur.
