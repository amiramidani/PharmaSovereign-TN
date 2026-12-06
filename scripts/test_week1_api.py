import os
from getpass import getpass
import requests

BASE = "http://127.0.0.1:8000"
PASSWORD = os.environ.get("PHARMA_DEMO_PASSWORD") or getpass("Local demo password: ")
if not PASSWORD:
    raise SystemExit("Demo password required")

accounts = [
    ("demo_pharmacist", "PHARMACIST", 1),
    ("demo_auditor", "REGIONAL_AUDITOR", 2),
    ("demo_admin", "NATIONAL_ADMIN", 5),
    ("demo_agent", "AGENT_SERVICE", 5),
]

tokens = {}

print("===== JWT AND REST TESTS =====")

for username, role, expected_count in accounts:

    response = requests.post(
        f"{BASE}/api/auth/login/",
        json={
            "username": username,
            "password": PASSWORD,
        },
        timeout=10,
    )

    assert response.status_code == 200, (
        username, response.status_code
    )

    data = response.json()
    token = data["access"]
    tokens[role] = token

    print(f"[PASS] Login: {role}")

    response = requests.get(
        f"{BASE}/api/v1/batches/",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10,
    )

    assert response.status_code == 200

    batches = response.json()
    assert len(batches) == expected_count, (
        role, len(batches), expected_count
    )

    print(f"[PASS] {role}: {len(batches)} visible batches")

print("\n===== GRAPHQL TESTS =====")

query = """
{
    pharmacyNodes {
        name
        governorate
        batches {
            gtin
            lotNumber
            latestReadings {
                temperatureC
            }
        }
    }
}
"""

for role, expected_count in [
    ("PHARMACIST", 1),
    ("REGIONAL_AUDITOR", 2),
    ("NATIONAL_ADMIN", 5),
    ("AGENT_SERVICE", 5),
]:

    response = requests.post(
        f"{BASE}/graphql/",
        json={"query": query},
        headers={
            "Authorization": f"Bearer {tokens[role]}"
        },
        timeout=10,
    )

    assert response.status_code == 200

    result = response.json()
    assert not result.get("errors"), result

    nodes = result["data"]["pharmacyNodes"]

    assert len(nodes) == expected_count, (
        role, len(nodes), expected_count
    )

    print(f"[PASS] GraphQL {role}: {len(nodes)} nodes")

print("\n===== ALL TESTS PASSED =====")
