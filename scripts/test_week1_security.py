import requests

BASE = "http://127.0.0.1:8000"
PASSWORD = "PharmaDemo2026!Local"


def login(username):
    r = requests.post(
        f"{BASE}/api/auth/login/",
        json={
            "username": username,
            "password": PASSWORD
        },
        timeout=10
    )
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["access"]}


def check(response, expected, name):
    assert response.status_code == expected, (
        name, response.status_code, response.text
    )
    print(f"[PASS] {name}: HTTP {expected}")


admin = login("demo_admin")
pharmacist = login("demo_pharmacist")
auditor = login("demo_auditor")
agent = login("demo_agent")

r = requests.get(
    f"{BASE}/api/v1/batches/",
    headers=admin,
    timeout=10
)
r.raise_for_status()
batches = r.json()

batch = next(
    b for b in batches if b["lot_number"] == "LOT-001"
)
foreign_batch = next(
    b for b in batches if b["lot_number"] == "LOT-003"
)

batch_id = batch["id"]
foreign_id = foreign_batch["id"]

url = f"{BASE}/api/v1/batches/{batch_id}/"

print("===== SECURITY TESTS =====")

# Modification interdite du numero de lot
r = requests.patch(
    url,
    headers=pharmacist,
    json={"lot_number": "FAKE-LOT"},
    timeout=10
)
check(r, 400, "Direct lot identity modification blocked")

# Modification interdite du detenteur
r = requests.patch(
    url,
    headers=pharmacist,
    json={"current_node": foreign_batch["current_node"]},
    timeout=10
)
check(r, 400, "Direct custody modification blocked")

# Consultation interdite d'un lot externe
r = requests.get(
    f"{BASE}/api/v1/batches/{foreign_id}/",
    headers=pharmacist,
    timeout=10
)
check(r, 404, "Foreign batch access blocked")

# Suppression interdite
r = requests.delete(
    url,
    headers=admin,
    timeout=10
)
check(r, 405, "Batch deletion blocked")

# Auditeur : lecture uniquement
r = requests.patch(
    url,
    headers=auditor,
    json={"lot_number": "AUDIT-CHANGE"},
    timeout=10
)
check(r, 403, "Auditor write blocked")

# Agent : lecture uniquement
r = requests.patch(
    url,
    headers=agent,
    json={"lot_number": "AGENT-CHANGE"},
    timeout=10
)
check(r, 403, "Agent write blocked")

# Transfert non autorise
r = requests.post(
    f"{BASE}/api/v1/custody-transfers/",
    headers=pharmacist,
    json={
        "batch": foreign_id,
        "from_node": foreign_batch["current_node"],
        "to_node": batch["current_node"]
    },
    timeout=10
)
check(r, 403, "Unauthorized custody transfer blocked")

print("\n===== ALL SECURITY TESTS PASSED =====")
