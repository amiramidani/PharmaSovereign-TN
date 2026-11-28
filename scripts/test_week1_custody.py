import requests

BASE = "http://127.0.0.1:8000"

response = requests.post(
    f"{BASE}/api/auth/login/",
    json={
        "username": "demo_admin",
        "password": "PharmaDemo2026!Local"
    },
    timeout=10
)
response.raise_for_status()

headers = {
    "Authorization": "Bearer " + response.json()["access"]
}

def get(path):
    r = requests.get(BASE + path, headers=headers, timeout=10)
    r.raise_for_status()
    return r.json()

batches = get("/api/v1/batches/")
nodes = get("/api/v1/pharmacy-nodes/")

batch = next(b for b in batches if b["lot_number"] == "LOT-002")
source = batch["current_node"]

destination = next(
    n["id"] for n in nodes
    if n["governorate"] == "Sfax"
)

assert source != destination

payload = {
    "batch": batch["id"],
    "from_node": source,
    "to_node": destination
}

url = f"{BASE}/api/v1/custody-transfers/"

# 1. Transfert valide
r = requests.post(
    url, headers=headers, json=payload, timeout=10
)

assert r.status_code == 201, r.text
transfer_id = r.json()["id"]
print("[PASS] Valid custody transfer created")

# 2. Verification du nouveau detenteur
updated = get(f"/api/v1/batches/{batch['id']}/")

assert updated["current_node"] == destination
assert updated["assigned_governorate"] == "Sfax"
print("[PASS] Batch holder and governorate updated")

# 3. Verification de l'historique
history = get(
    f"/api/v1/custody-transfers/?batch={batch['id']}"
)

assert any(t["id"] == transfer_id for t in history)
print("[PASS] Custody history preserved")

# 4. Rejet du transfert repete
r = requests.post(
    url, headers=headers, json=payload, timeout=10
)

assert r.status_code == 400, r.text
print("[PASS] Duplicate transfer rejected")

# 5. Interdiction de supprimer l'historique
r = requests.delete(
    url + str(transfer_id) + "/",
    headers=headers,
    timeout=10
)

assert r.status_code == 405, r.text
print("[PASS] Custody history deletion blocked")

# 6. Retour du lot a son detenteur initial
r = requests.post(
    url,
    headers=headers,
    json={
        "batch": batch["id"],
        "from_node": destination,
        "to_node": source
    },
    timeout=10
)

assert r.status_code == 201, r.text

restored = get(f"/api/v1/batches/{batch['id']}/")
assert restored["current_node"] == source
print("[PASS] Batch returned to original holder")

print("===== ALL CUSTODY TESTS PASSED =====")
