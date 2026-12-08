# Simulation prospective à J+1

Le dashboard distingue les résultats historiques de 2025 et un scénario prospectif calculé pour demain (heure de Tunis). Pour chaque série établissement/GTIN, 60 journées synthétiques de demande sont rééchantillonnées selon le jour de semaine, à partir des 180 dernières observations disponibles au plus tard à la date de référence. Une politique de stock et de délais de livraison simulés produit le stock de clôture. Le modèle entraîné et les 13 caractéristiques causales existants prédisent ensuite la demande à J+1. Le déficit est calculé sans livraison confirmée. Aucun résultat futur observé n'est utilisé.

Scénario indépendant de PostgreSQL : aucune modification des 109 500 observations, des splits ML, de l'agent ou des reçus. L'assistant reste sur ses dates historiques. Les métriques historiques ne sont pas une mesure de précision prospective. Données fictives, pas de prévision réelle des stocks tunisiens.

Validation : `python -m unittest discover -s tests -p test_pharma_prospective.py -v` dans l'image applicative.
