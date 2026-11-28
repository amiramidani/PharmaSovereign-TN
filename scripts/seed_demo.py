from datetime import timedelta
from django.utils import timezone
from tunisovereign_core.models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
)

# Creation des pharmacies
nodes = {}

for name, region, node_type in [
    ("PCT Tunis", "Tunis", "PCT_DEPOT"),
    ("Charles Nicolle", "Tunis", "HOSPITAL_PHARMACY"),
    ("Hedi Chaker", "Sfax", "HOSPITAL_PHARMACY"),
    ("Hopital Jendouba", "Jendouba", "HOSPITAL_PHARMACY"),
    ("Hopital Tataouine", "Tataouine", "HOSPITAL_PHARMACY"),
]:
    node, _ = PharmacyNode.objects.get_or_create(
        name=name,
        governorate=region,
        defaults={"node_type": node_type},
    )
    nodes[name] = node

# Creation des quatre roles
accounts = [
    ("demo_pharmacist", "PHARMACIST", "Tunis", nodes["PCT Tunis"]),
    ("demo_auditor", "REGIONAL_AUDITOR", "Tunis", None),
    ("demo_admin", "NATIONAL_ADMIN", "Tunis", None),
    ("demo_agent", "AGENT_SERVICE", "Tunis", None),
]

for username, role, region, node in accounts:
    user, created = StakeholderUser.objects.get_or_create(
        username=username,
        defaults={
            "role": role,
            "governorate": region,
            "pharmacy_node": node,
        },
    )

    if created:
        user.set_password("PharmaDemo2026!Local")
        user.save()

# Creation des lots fictifs
for lot, node_name in [
    ("LOT-001", "PCT Tunis"),
    ("LOT-002", "Charles Nicolle"),
    ("LOT-003", "Hedi Chaker"),
    ("LOT-004", "Hopital Jendouba"),
    ("LOT-005", "Hopital Tataouine"),
]:
    node = nodes[node_name]

    MedicineBatch.objects.get_or_create(
        gtin="06130000123456",
        lot_number=lot,
        defaults={
            "current_node": node,
            "assigned_governorate": node.governorate,
            "expiry_date": timezone.localdate() + timedelta(days=365),
        },
    )

print("===== DEMO DATA CREATED =====")
print("Users:", StakeholderUser.objects.count())
print("Pharmacies:", PharmacyNode.objects.count())
print("Batches:", MedicineBatch.objects.count())
