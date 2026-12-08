"""Generate final release documentation from actual models and acceptance results."""
import os, json, hashlib
from pathlib import Path
ROOT=Path('/work')
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.apps import apps
models=sorted(apps.get_app_config('tunisovereign_core').get_models(),key=lambda m:m.__name__)
names={m.__name__ for m in models}
assert {'PharmaNotification','MedicineBatch','OnChainZKReceipt','CustodyAnchorRequest'}<=names
report=json.loads((ROOT/'reports/final_acceptance_runtime.json').read_text())
assert report['total']==len(report['checks'])==26 and report['passed']==sum(x['passed'] for x in report['checks'])
assert report['passed']==26, 'Do not describe an incomplete campaign as accepted'
lines=['# UML final — PharmaSovereign-TN','', 'Métadonnées des modèles Django actuels, y compris migration 0009. Les modèles externes sont représentés sans leurs attributs.','', '```mermaid','classDiagram']
relations=[];external=set()
for m in models:
    lines.append(f'class {m.__name__} {{')
    for f in [*m._meta.local_fields,*m._meta.local_many_to_many]:
        lines.append(f'  +{f.get_internal_type()} {f.name}')
        if f.is_relation and f.related_model:
            target=f.related_model.__name__
            if target not in names: external.add(target)
            if f.many_to_many: left,right='0..*','0..*'
            else: left='0..1' if f.null else '1';right='0..1' if f.one_to_one or f.unique else '0..*'
            relations.append(f'{target} "{left}" -- "{right}" {m.__name__} : {f.name}')
    lines.append('}')
lines += [f'class {n}' for n in sorted(external)]+relations+['```','','## Contraintes et index','','| Modèle | Contraintes | Index |','|---|---|---|']
for m in models:
    lines.append(f"| {m.__name__} | {', '.join(c.name for c in m._meta.constraints) or '—'} | {', '.join(i.name for i in m._meta.indexes) or '—'} |")
lines += ['', '## Séquences complémentaires Week 4', '', 'Les séquences télémétrie gRPC, anti-diversion et garde numérique isolée restent dans [06_v4_current_models_and_sequences.md](06_v4_current_models_and_sequences.md).', '', '```mermaid','sequenceDiagram','    participant U as Dashboard','    participant D as REST Django JWT','    participant A as V4 LangGraph Ollama','    participant M as FastMCP ML','    participant P as PostgreSQL','    U->>D: Consultation avec JWT','    D->>A: Intention et scope','    A->>M: Consultation autorisee','    M-->>A: Contexte et analyse','    A->>P: Checkpoint et trace','    A-->>D: Recommandation sans transfert automatique','    D-->>U: Resultat metier et details techniques','```','','```mermaid','sequenceDiagram','    participant D as Django','    participant N as n8n','    participant P as PostgreSQL','    participant U as Dashboard','    D->>N: Webhook authentifie','    N->>N: Valider type et identifiant','    N->>D: Callback authentifie','    D->>P: Notification dedupliquee','    U->>D: GET notifications avec JWT','    D-->>U: Boite de reception selon RBAC','```','', '```mermaid','sequenceDiagram','    participant U as Dashboard','    participant D as Django','    participant P as PostgreSQL','    participant B as Anvil','    U->>D: GET receipt verify avec JWT','    D->>P: Charger recu autorise','    D->>B: Lire transaction et commitment','    B-->>D: Donnees de la chaine','    D-->>U: Resultat de verification','```','']
output=ROOT/'docs/uml/07_final_models_and_week4_sequences.md'
output.write_text('\n'.join(lines),encoding='utf-8')
summary=['# Validation technique finale — PharmaSovereign-TN','',f"Campagne locale enregistrée : **{report['passed']}/{report['total']} contrôles réussis**. Ce résultat ne constitue ni une note sur 20 ni une certification de production.",'', '| Contrôle | Résultat | Durée mesurée |','|---|---|---:|']
for row in report['checks']:
    duration=f"{row['seconds']:.2f} s" if 'seconds' in row else '—'
    summary.append(f"| {row['check']} | {'OK' if row['passed'] else 'À revoir'} | {duration} |")
summary += ['', '## Périmètre', '', '- Interface métier, REST/GraphQL/gRPC, V4, Ollama, MCP, ML, SSE, n8n et vérification d’un certificat local.', '- Les requêtes françaises/anglaises explicites sont des consultations en lecture seule; les traces conservent les prédictions du classifieur. La couverture linguistique générale n’est pas démontrée.', '- Données synthétiques et propositions de réapprovisionnement sans transfert automatique. Les preuves ERC-1155 historiques viennent de chaînes de test isolées.', '- Commitment vérifié sur Anvil; aucune revendication de preuve ZK complète ou de garde physique.', '- Voix expérimentale désactivée par défaut : exigence Voice/Text seulement partiellement satisfaite.', '- Installation neuve non certifiée : voir le README et les guides de configuration. Secrets, données locales, modèle vocal optionnel et credentials n8n ne sont pas distribués.', '', '## Sources et documentation', '', '- [Rapport JSON mesuré](../../reports/final_acceptance_runtime.json)', '- [UML final](../uml/07_final_models_and_week4_sequences.md)', '- [Validation Weeks 1–3](00_RELEASE_V4.md) (historique)', '- [Intégration Week 4](../week4_integration.md)', '- [Acceptation finale](../week4_final_acceptance.md)', '', '## Empreintes SHA-256 de la version contrôlée', '']
for name in ['agent/pharma_darja_v4.py','backend/tunisovereign_core/models.py','backend/tunisovereign_core/pharma_inventory_features.py','backend/tunisovereign_core/pharma_inventory_service.py','backend/tunisovereign_core/pharma_week4_api.py','dashboard/live_pages.py','dashboard/streamlit_command_center.py','docker-compose.override.yml','workflows/pharma_alerts.json','scripts/final_acceptance_runtime.py','reports/final_acceptance_runtime.json']:
    summary.append(f'- `{name}` : `{hashlib.sha256((ROOT/name).read_bytes()).hexdigest()}`')
(ROOT/'docs/final/07_FINAL_ACCEPTANCE.md').write_text('\n'.join(summary)+'\n',encoding='utf-8')
print('[OK] UML final:',len(models),'models,',len(relations),'relations')
print('[OK] Final measured report and source hashes generated')
