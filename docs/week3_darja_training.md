# W3.14 — Darja NLP expérimental

Le classifieur supervisé apprend des coefficients sur TF-IDF caractères (2–5) et mots (1–2). Comparaison régression logistique / Complement Naive Bayes sur validation. Les identifiants, nombres et régions sont masqués pour éviter que la classification dépende des valeurs. La sélection se fait sur le F1 macro de validation, pas sur le test. Le seuil de 0,45 est une règle prudente initiale, non une probabilité calibrée ; pour une demande de transfert, le seuil minimal est 0,75. Le modèle est réentraîné dans l'environnement Docker du projet, car joblib ne garantit pas la compatibilité inter-version scikit-learn.

## Données
Les 182 familles de formulations sont synthétiques, rédigées pour ce projet. Les variantes de chaque famille restent dans un seul split ; aucune annotation par locuteur humain indépendant n'a encore été faite. Les 24 gouvernorats sont inclus dans le dictionnaire d'entités ; cela ne signifie pas que les dialectes régionaux sont tous maîtrisés. Le corpus n'inclut aucun dossier patient ni donnée métier. Les préfixes et substitutions augmentent le nombre de lignes, mais pas le nombre de formulations indépendantes.

## Ressources publiques identifiées, non intégrées à ce premier entraînement
- TUNIZI (iCompass), dépôt MIT, https://github.com/iCompass-ai/TUNIZI — annotations de sentiment, pas d'intentions pharmaceutiques. Fourati et al., 2020 et 2021. Relecture des licences et annotation métier nécessaires avant réutilisation.
- TArC (Gugliotta et al.), https://github.com/eligugliotta/tarc — CC BY-NC-SA 4.0 selon le dépôt ; annotation linguistique Arabizi/CODA, non adaptée directement à la classification pharmaceutique. Respecter les contraintes de partage et d'utilisation.
- Tunisia.AI, https://huggingface.co/datasets/tunis-ai/tunisian-msa-parallel-corpus-evaluated — CC BY 4.0 ; corpus parallèle partiellement synthétique Tunis/Sfax. Pas d'annotation pharmaceutique.

Il est incorrect d'attribuer des labels métier à ces corpus sans annotation. Ils ne sont ni téléchargés ni utilisés par ce patch. Une évaluation indépendante par des locuteurs tunisiens demeure requise.

## Exécution
Depuis la racine : `python scripts/train_pharma_darja.py` dans l'environnement contenant scikit-learn et joblib. Les fichiers `data/darja/corpus.csv`, `artifacts/darja/intent_model.joblib`, `reports/darja/training_metrics.json` et `reports/darja/test_predictions.csv` sont générés localement. `python scripts/train_pharma_darja.py --benchmark-qwen --per-class 4` compare les quatre méthodes sur 28 exemples du test ; sans `--per-class`, évaluation complète sur 84 exemples. Les réponses Qwen sont réellement interrogées, et les mêmes réponses sont réutilisées pour le calcul hybride. Les pannes sont comptées. Il ne s'agit pas d'une mesure de latence de l'API complète. Ne jamais utiliser le test pour ajuster les paramètres ensuite ; prévoir un nouveau test indépendant pour une version ultérieure.

## Intégration expérimentale
`PHARMA_DARJA_HYBRID=1` active le modèle sur les demandes textuelles dans `run_secure_agent`, seulement si aucun adaptateur structuré n'est fourni. Le modèle historique reste le comportement par défaut tant que le benchmark Qwen n'est pas vérifié. Les scans et gRPC structurés ne sont pas modifiés. Toute divergence, incertitude, entité contradictoire ou négation de transfert identifiée entraîne une clarification. Les règles restent non exhaustives. Aucun transfert n'est exécuté par le modèle, les autorisations et les contrôles blockchain restent indépendants. Ne charger que le fichier joblib généré localement de confiance.

## Limites
Pas de fine-tuning de Qwen ; apprentissage supervisé du classifieur léger uniquement. Les scores synthétiques ne démontrent pas une compréhension générale de la Darja. Extraction de lots limitée aux identifiants LOT-... ; les quantités écrites en toutes lettres et les alias non reconnus nécessitent clarification. L'évaluation par des utilisateurs, les entités et les erreurs critiques doivent être enrichies avant activation permanente.
