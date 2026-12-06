from datetime import timedelta
from pathlib import Path
from uuid import UUID
import csv
import os
import secrets
from django.db import connection, transaction
from django.utils import timezone
from tunisovereign_core.models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
)


with transaction.atomic():
    # Reuse canonical pharmacy UUIDs

    inventory_path = Path.cwd() / "data" / "pharma_inventory.csv"

    identities = {}

    with inventory_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):

            key = (row["pharmacy_node"], row["governorate"])
            node_id = UUID(row["pharmacy_node_id"])

            if key in identities and identities[key] != node_id:
                raise ValueError("Conflicting pharmacy UUIDs")

            identities[key] = node_id

    definitions = [
        ("PCT Tunis", "Tunis", "PCT_DEPOT"),
        ("Charles Nicolle", "Tunis", "HOSPITAL_PHARMACY"),
        ("Hedi Chaker", "Sfax", "HOSPITAL_PHARMACY"),
        ("Hopital Jendouba", "Jendouba", "HOSPITAL_PHARMACY"),
        ("Hopital Tataouine", "Tataouine", "HOSPITAL_PHARMACY"),
    ]

    expected = {
        (name, region)
        for name, region, _ in definitions
    }

    if set(identities) != expected:
        raise ValueError("Unexpected CSV pharmacy identities")

    if len(set(identities.values())) != 5:
        raise ValueError("Pharmacy UUIDs must be unique")

    nodes = {}

    for name, region, node_type in definitions:

        node_id = identities[(name, region)]

        existing = PharmacyNode.objects.filter(
            name=name,
            governorate=region,
        )

        if existing.exclude(pk=node_id).exists():
            raise ValueError(
                f"Existing pharmacy UUID conflict: {name}"
            )

        node, created = PharmacyNode.objects.get_or_create(
            pk=node_id,
            defaults={
                "name": name,
                "governorate": region,
                "node_type": node_type,
            },
        )

        if (
            node.name != name
            or node.governorate != region
            or node.node_type != node_type
        ):
            raise ValueError(
                f"Pharmacy metadata conflict: {name}"
            )

        nodes[name] = node

        print("[PASS] Canonical pharmacy:", name, node.pk)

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
            password = os.environ.get("PHARMA_DEMO_PASSWORD")
            if not password:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_database()")
                    database = cursor.fetchone()[0]
                if database != "test_tunisovereign_db":
                    raise RuntimeError(
                        "Set PHARMA_DEMO_PASSWORD before creating demo accounts"
                    )
                password = secrets.token_urlsafe(32)
            if len(password) < 16:
                raise ValueError("Demo password must contain at least 16 characters")
            user.set_password(password)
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
            gtin="06130000123455",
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
