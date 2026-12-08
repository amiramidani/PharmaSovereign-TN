"""Week 4 live pages. All data goes through the backend, so its role rules apply."""

import json
import os
import time

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

API = os.environ.get("BACKEND_URL", "http://backend:8000").rstrip("/")
RPC = os.environ.get("ANVIL_URL", "http://anvil-blockchain:8545")

# Approximate governorate centres, not exact pharmacy addresses.
COORDS = {
    "Tunis": (36.8065, 10.1815),
    "Sfax": (34.7406, 10.7603),
    "Jendouba": (36.5011, 8.7802),
    "Tataouine": (32.9297, 10.4518),
}


def call(method, path, timeout=30, **kwargs):
    """Backend request. Returns JSON, or None after showing the error."""
    headers = {}
    if "token" in st.session_state:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        r = requests.request(method, API + path, headers=headers, timeout=timeout, **kwargs)
    except requests.Timeout:
        st.error("Le service prend trop de temps. Aucune réponse confirmée. Réessayez avec une demande précise.")
        return None
    except requests.RequestException:
        st.error("Service indisponible. Vérifiez la connexion au backend.")
        return None
    if r.status_code == 401:
        st.session_state.pop("token", None)
        st.session_state.pop("last_run", None)
        st.error("Identifiants incorrects ou session expirée. Reconnectez-vous.")
        return None
    if r.status_code == 403:
        st.warning("Accès refusé : votre rôle ne permet pas cette opération.")
        return None
    if r.status_code == 503:
        st.error("Service temporairement indisponible (503). Aucune opération confirmée. Réessayez après vérification.")
        return None
    if r.status_code >= 400:
        st.error(f"Requête refusée (HTTP {r.status_code}).")
        return None
    try:
        return r.json()
    except ValueError:
        st.error("Réponse du serveur invalide.")
        return None


def login_box():
    with st.sidebar:
        st.divider()
        if "token" in st.session_state:
            st.success(f"Connecté : {st.session_state.username}")
            if st.button("Se déconnecter"):
                st.session_state.clear()
                st.rerun()
            return
        with st.form("login"):
            username = st.text_input("Identifiant")
            password = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter"):
                data = call("POST", "/api/auth/login/",
                            json={"username": username, "password": password})
                if data:
                    st.session_state.token = data["access"]
                    st.session_state.username = username
                    st.rerun()


def region_filter(rows, key):
    regions = sorted({r["governorate"] for r in rows})
    chosen = st.multiselect("Gouvernorats", regions, default=regions, key=key)
    return [r for r in rows if r["governorate"] in chosen]


def map_page():
    st.header("Carte des gouvernorats")
    nodes = call("GET", "/api/v1/pharmacy-nodes/")
    batches = call("GET", "/api/v1/batches/")
    events = call("GET", "/api/v1/anomalies/")
    if nodes is None or batches is None or events is None:
        return
    nodes = region_filter(nodes, "map_regions")
    batch_node = {b["id"]: b["current_node"] for b in batches}
    rows = []
    for region in sorted({n["governorate"] for n in nodes}):
        ids = {n["id"] for n in nodes if n["governorate"] == region}
        found = [e for e in events if batch_node.get(e["batch"]) in ids]
        lat, lon = COORDS.get(region, (None, None))
        rows.append({
            "governorate": region, "lat": lat, "lon": lon,
            "pharmacies": len(ids),
            "batches": sum(node in ids for node in batch_node.values()),
            "anomalies": len(found),
            "critical": sum(e["severity"] == "CRITICAL" for e in found),
        })
    if not rows:
        st.info("Aucune pharmacie dans cette sélection.")
        return
    df = pd.DataFrame(rows)
    fig = go.Figure(go.Scattermap(
        lat=df.lat, lon=df.lon, mode="markers+text", text=df.governorate,
        textposition="top right",
        marker={"size": 18, "color": ["#C7444E" if c else "#079C78" for c in df.critical]},
        customdata=df[["pharmacies", "batches", "anomalies", "critical"]],
        hovertemplate="%{text}<br>Pharmacies: %{customdata[0]}<br>Batches: %{customdata[1]}"
                      "<br>Anomalies: %{customdata[2]}<br>Critical: %{customdata[3]}<extra></extra>",
    ))
    fig.update_layout(
        map={"style": "open-street-map", "center": {"lat": 34.9, "lon": 9.8}, "zoom": 5},
        height=560, margin={"l": 0, "r": 0, "t": 0, "b": 0},
    )
    st.plotly_chart(fig)
    st.caption("Rouge : au moins une alerte critique enregistrée. Vert : aucune alerte critique enregistrée. Données de démonstration.")
    st.dataframe(df.drop(columns=["lat", "lon"]), hide_index=True)


@st.fragment(run_every="10s")
def temperature_view(batch_id):
    readings = call("GET", f"/api/v1/readings/?batch={batch_id}")
    events = call("GET", f"/api/v1/anomalies/?batch={batch_id}")
    if readings is None or events is None:
        return
    if not readings:
        st.info("Aucun relevé pour ce lot.")
        return
    df = pd.DataFrame(readings)
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601")
    df = df.sort_values("timestamp")
    c1, c2, c3 = st.columns(3)
    c1.metric("Relevés", len(df))
    c2.metric("Dernière température", f"{df.temperature_c.iloc[-1]:.2f} °C")
    c3.metric("Événements enregistrés", len(events))
    fig = px.line(df, x="timestamp", y="temperature_c", labels={"timestamp":"Date et heure", "temperature_c":"Température (°C)"}, color_discrete_sequence=["#168EAA"])
    fig.update_layout(height=390, margin=dict(l=10,r=10,t=15,b=10))
    fig.add_hrect(y0=2, y1=8, fillcolor="green", opacity=0.12, line_width=0)
    flagged = {e.get("source_reading") for e in events if e.get("source_reading") is not None}
    marked = df[df.id.isin(flagged)]
    fig.add_scatter(x=marked.timestamp, y=marked.temperature_c, mode="markers",
                    name="Anomalie", marker={"color": "#C7444E", "size": 9})
    st.plotly_chart(fig)
    if events:
        st.subheader("Alertes enregistrées")
        columns={"detected_at":"Date", "anomaly_type":"Type", "severity":"Gravité", "detection_method":"Détection"}
        st.dataframe(pd.DataFrame(events)[list(columns)].rename(columns=columns), hide_index=True, height=280)


def temperature_page():
    st.header("Températures et anomalies en direct")
    st.caption("Actualisation toutes les 10 secondes.")
    batches = call("GET", "/api/v1/batches/")
    if not batches:
        return
    labels = {f"{b['lot_number']} ({b['assigned_governorate']})": b["id"] for b in batches}
    temperature_view(labels[st.selectbox("Lot", list(labels))])


def stream_page():
    st.header("Flux en direct (SSE)")
    st.caption("Écoute pendant 90 secondes. Démarrez le simulateur après avoir cliqué.")
    if not st.button("Écouter le flux"):
        return
    status, chart, alerts = st.empty(), st.empty(), st.empty()
    readings, found, name = [], [], None
    try:
        with requests.get(API + "/api/v1/stream/", stream=True, timeout=(5, 30),
                          headers={"Authorization": f"Bearer {st.session_state.token}"}) as r:
            if r.status_code != 200:
                st.error(f"Stream refused (HTTP {r.status_code}). Sign in again.")
                return
            for line in r.iter_lines(chunk_size=1, decode_unicode=True):
                if line.startswith("event: "):
                    name = line[7:]
                    if name == "ready":
                        status.info("Connecté. En attente de nouveaux événements…")
                    if name == "authorization_ended":
                        status.warning("Session expirée. Reconnectez-vous.")
                    if name == "end":
                        status.success("Écoute terminée.")
                elif line.startswith("data: ") and name == "reading":
                    readings.append(json.loads(line[6:]))
                    status.info(f"{len(readings)} readings, {len(found)} anomalies received")
                    df = pd.DataFrame(readings)
                    df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601")
                    chart.line_chart(df, x="timestamp", y="temperature_c")
                elif line.startswith("data: ") and name == "anomaly":
                    found.insert(0, json.loads(line[6:]))
                    alerts.dataframe(pd.DataFrame(found), hide_index=True)
    except requests.RequestException:
        st.error("Flux interrompu.")


def agent_page():
    st.header("Assistant pharmaceutique")
    st.caption("Posez votre question en darja (alphabet arabe ou latin), français ou anglais. Réponse métier en français. Aucun transfert automatique.")
    examples = {
        "Darja · pénuries à Tunis": "Fama na9s fel dwa fi Tunis?",
        "Darja arabe · pénuries à Tunis": "فما نقص في الدواء في تونس؟",
        "Darja · stock à Sfax": "Thabetli stock GTIN 00000009000018 fi Sfax",
        "Français · pénuries à Tunis": "Pénuries de médicaments à Tunis",
        "Français · stock à Sfax": "Vérifie le stock GTIN 00000009000018 à Sfax",
        "English · shortages in Tunis": "Medicine shortages in Tunis",
        "English · stock in Sfax": "Check stock GTIN 00000009000018 in Sfax",
        "Darja · demande ambiguë": "Choufli stock w temperature",
    }
    selected = st.selectbox("Exemples de demandes (facultatif)", ["Écrire ma demande", *examples])
    if selected in examples and st.button("Utiliser cet exemple"):
        st.session_state["agent_text"] = examples[selected]
        st.session_state.pop("last_run", None)
    st.caption("Texte multilingue · V4 + Qwen via Ollama · les demandes ambiguës nécessitent une précision. Pour les stocks historiques, activez la démonstration synthétique (administrateur).")
    if os.environ.get("PHARMA_VOICE_GROQ_ENABLED") == "1" and hasattr(st, "audio_input"):
        with st.expander("🎙️ Demande vocale — Whisper Groq", expanded=True):
            st.caption("Audio de démonstration uniquement (30 secondes maximum). La transcription est effectuée sur les serveurs de Groq ; Ollama reste local. Aucun envoi automatique à l’agent.")
            lang = st.selectbox("Langue parlée", ["Darja tunisienne", "Français", "English", "Détection automatique"], key="voice_language")
            code = {"Darja tunisienne":"ar", "Français":"fr", "English":"en", "Détection automatique":"auto"}[lang]
            consent = st.checkbox("J’accepte l’envoi de cet audio de démonstration à Groq, sans données personnelles ni médicales.", key="voice_cloud_consent")
            audio = st.audio_input("Enregistrer une demande", disabled=not consent, key="voice_groq_audio")
            if st.button("Transcrire avec Whisper", disabled=not (consent and audio), key="voice_groq_submit"):
                st.session_state.pop("last_run", None)
                started = time.monotonic()
                with st.spinner("Transcription vocale en cours…"):
                    result = call("POST", "/api/v1/voice-transcription/", timeout=(5, 75),
                                  files={"audio": ("demo.wav", audio.getvalue(), "audio/wav")},
                                  data={"provider":"groq", "consent":"yes", "cloud_consent":"yes", "language":code})
                if result and result.get("text"):
                    st.session_state["agent_text"] = result["text"]
                    st.success(f"Transcription terminée en {time.monotonic()-started:.1f} s. Relisez et corrigez le texte avant de l’envoyer.")
                else:
                    st.info("Vous pouvez toujours saisir votre demande au clavier.")
    with st.form("agent"):
        text = st.text_area("Votre demande", value="", placeholder="Ex. Fama na9s fel dwa fi Tunis?", max_chars=2000, key="agent_text")
        synthetic = st.checkbox("Utiliser les stocks de démonstration (données synthétiques)", value=False)
        reference = st.date_input("Date de référence de la démonstration", value=pd.Timestamp("2025-12-30").date())
        plan_requested = st.checkbox("Étudier aussi un plan de réapprovisionnement (simulation, administrateur uniquement)", value=False)
        submitted = st.form_submit_button("Envoyer à l’assistant", type="primary", use_container_width=True)
    if submitted:
        # Remove previous response BEFORE submitting so a failed request cannot show stale results.
        st.session_state.pop("last_run", None)
        if not text.strip():
            st.warning("Saisissez une demande.")
            return
        if plan_requested and not synthetic:
            st.warning("Le plan de réapprovisionnement nécessite le mode synthétique.")
            return
        started = time.monotonic()
        with st.spinner("Analyse de la demande et consultation des données…"):
            if synthetic:
                data = call("POST", "/api/v1/pharma-agent/", timeout=(5, 150), json={"text": text, "synthetic": True, "as_of": reference.isoformat(), "enable_rebalancing": plan_requested})
            else:
                data = call("POST", "/api/v1/darja-intent/", timeout=(5, 150), json={"text": text})
        if data:
            st.session_state.last_run = {"data": data, "question": text, "elapsed": time.monotonic()-started}
    saved = st.session_state.get("last_run")
    if not isinstance(saved, dict) or "data" not in saved:
        return
    data = saved["data"]
    parsed = data.get("parsed_intent") or {}
    analysis = data.get("analysis") or {}
    labels = {"CHECK_SHORTAGE":"Risque de pénurie", "CHECK_STOCK":"Consultation du stock", "VERIFY_BATCH":"Vérification d'un lot", "CHECK_COLD_CHAIN":"Chaîne du froid", "REQUEST_TRANSFER":"Demande de transfert", "UNKNOWN":"Demande non reconnue", "AMBIGUOUS":"Demande à préciser"}
    status = data.get("status")
    st.divider()
    st.subheader("Résultat de la consultation")
    status_labels = {"CONTEXT_READY": "Consultation terminée", "CLARIFICATION_REQUIRED": "Précision nécessaire", "NO_DATA": "Données indisponibles", "COVERAGE_UNCONFIRMED": "Couverture non confirmée", "PENDING_HUMAN_REVIEW": "Validation humaine nécessaire"}
    st.write("**État :** " + status_labels.get(status, "Vérification nécessaire"))
    st.caption(f"Demande : {saved['question']} · Durée : {saved['elapsed']:.1f} s")
    if data.get("synthetic"):
        st.warning("Démonstration synthétique : ces chiffres ne décrivent pas les stocks réels actuels.")
    recommendation = data.get("recommendation") or "Aucune recommandation confirmée."
    recommendation = recommendation.removeprefix("[DEMONSTRATION SYNTHETIQUE] ")
    if status == "CONTEXT_READY":
        st.success(recommendation)
    elif status == "CLARIFICATION_REQUIRED":
        st.warning(recommendation)
        st.info("Précisez votre demande : pénurie ou stock ? Indiquez un gouvernorat (Tunis, Sfax…), le GTIN pour le stock ou le numéro de lot pour la chaîne du froid.")
    elif status in ("NO_DATA", "COVERAGE_UNCONFIRMED", "PENDING_HUMAN_REVIEW"):
        st.warning(recommendation)
    else:
        st.error(recommendation)
    c1,c2,c3 = st.columns(3)
    c1.metric("Demande", labels.get(parsed.get("intent"), "À préciser"))
    c2.metric("Gouvernorat", ", ".join(parsed.get("governorates") or []) or "Non précisé")
    c3.metric("Temps de réponse", f"{saved['elapsed']:.1f} s")
    if analysis.get("as_of"):
        st.caption("Date de référence : " + str(analysis["as_of"]))
    findings = analysis.get("findings") or []
    if findings and all(isinstance(r,dict) for r in findings):
        if parsed.get("intent") == "CHECK_SHORTAGE":
            st.metric("Risques de pénurie identifiés à 24 h", len(findings))
        st.subheader("Données consultées")
        df = pd.DataFrame(findings)
        names = {"gtin":"GTIN", "pharmacy":"Établissement", "governorate":"Gouvernorat", "available_stock":"Stock disponible", "predicted_demand":"Demande prévue", "deficit_24h":"Déficit prévu à 24 h", "forecast_date":"Date de prévision", "lot_number":"Lot", "expiry_date":"Expiration", "registered":"Enregistré", "expired":"Expiré", "current_node":"Établissement", "temperature_c":"Température (°C)", "severity":"Gravité", "timestamp":"Horodatage", "anomaly_type":"Anomalie", "cryptographic_authenticity_verified":"Authenticité cryptographique vérifiée"}
        columns = [col for col in names if col in df.columns]
        if columns:
            st.dataframe(df[columns].rename(columns=names), hide_index=True, use_container_width=True, height=min(420, 36 * (len(df) + 1) + 3))
    plan = data.get("rebalancing") or {}
    if isinstance(plan,dict) and plan.get("synthetic") is True:
        st.subheader("Plan de réapprovisionnement proposé")
        st.caption("Simulation uniquement · aucune exécution autorisée.")
        a,b,c=st.columns(3)
        a.metric("Déficit initial",str(plan.get("initial_deficit","—")))
        b.metric("Quantité proposée",str(plan.get("proposed_quantity","—")))
        c.metric("Déficit résiduel",str(plan.get("remaining_deficit","—")))
        proposals=plan.get("proposals") or []
        if proposals:
            frame=pd.DataFrame(proposals)
            fields={"gtin":"GTIN","from_pharmacy":"Donneur","to_pharmacy":"Destinataire","from_node_id":"ID donneur","to_node_id":"ID destinataire","quantity":"Quantité","status":"Statut de contrôle"}
            cols=[k for k in fields if k in frame.columns]
            if cols: st.dataframe(frame[cols].rename(columns=fields),hide_index=True,use_container_width=True)
        st.warning("Vérification humaine des lots et de la chaîne du froid obligatoire.")
    if data.get("requires_human_review") or analysis.get("requires_human_review"):
        st.info("Validation humaine requise avant toute décision opérationnelle.")
    st.caption("Aucune action ou transaction exécutée." if data.get("action_executed") is False else "État d'exécution à vérifier.")
    with st.expander("Détails techniques — V4, MCP, LangGraph et sécurité"):
        st.write("Intention :", parsed.get("intent"), "| Route :", parsed.get("hybrid_route"))
        if isinstance(parsed.get("classifier_confidence"),(int,float)):
            st.write(f"Score du classifieur : {parsed['classifier_confidence']:.1%} (pas une garantie d'exactitude)")
        st.write("Outils MCP :", ", ".join(data.get("mcp_tools_invoked") or []) or "Aucun")
        st.write("Exécution :", data.get("execution_id"), "| Checkpoint :", data.get("checkpoint_persisted", False))
        st.json({"parsed_intent": parsed, "analysis": analysis, "policy": data.get("policy"), "status": status})


TRACE_QUERY = """
query { pharmacyNodes { name governorate batches { lotNumber anomalies {
  id anomalyType severity detectedAt
  agentExecutions { id threadId triggerSource finalRecommendation createdAt }
} } } }
"""


def trace_page():
    st.header("Historique et traces de l’agent")
    own = call("GET", "/api/v1/my-agent-traces/")
    if own:
        for item in own:
            with st.expander(f"Execution {item['id']} — {item['intent']} / {item['status']}"):
                st.write("Checkpoint retrouvé :", item["checkpoint_found"])
                st.write(" → ".join(item["trace"]) or "Aucune étape persistée")
    st.subheader("Exécutions liées aux anomalies")
    st.caption("Exécutions liées aux anomalies via GraphQL (10 dernières par lot).")
    data = call("POST", "/graphql/", json={"query": TRACE_QUERY})
    if not data:
        return
    if data.get("errors"):
        st.error("GraphQL query failed.")
        return
    rows = [
        {"pharmacy": node["name"], "lot": batch["lotNumber"], "event": event["id"],
         "type": event["anomalyType"], "severity": event["severity"], **run}
        for node in data["data"]["pharmacyNodes"]
        for batch in node["batches"]
        for event in batch["anomalies"]
        for run in event["agentExecutions"]
    ]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        st.info("Aucune trace accessible pour votre rôle.")


def rpc(method, params):
    r = requests.post(RPC, timeout=10, json={
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    r.raise_for_status()
    body = r.json()
    if "error" in body:
        raise ValueError("RPC error")
    return body["result"]


def receipt_page():
    st.header("Traçabilité blockchain")
    st.caption("Certificats numériques sur Anvil · contrôle du commitment et de la transaction, sans transfert physique.")
    try:
        chain=int(rpc("eth_chainId",[]),16)
        block=int(rpc("eth_blockNumber",[]),16)
        a,b,c=st.columns(3)
        a.metric("Chaîne",str(chain))
        b.metric("Dernier bloc",str(block))
        c.metric("Réseau", "Anvil local" if chain==31337 else "À vérifier")
    except (requests.RequestException, ValueError, TypeError, KeyError):
        st.warning("Réseau blockchain indisponible : aucune preuve ne peut être confirmée actuellement.")
    receipts=call("GET","/api/v1/zk-receipts/")
    if receipts is None:
        return
    if not receipts:
        st.info("Aucun reçu enregistré et accessible. Les tests sur des chaînes isolées ne constituent pas des preuves sur cette chaîne.")
        st.caption("Un administrateur peut créer un certificat de démonstration à partir d'une consultation synthétique validée, en suivant le guide de livraison.")
        return
    st.metric("Reçus enregistrés",len(receipts))
    ids={f"Reçu #{r['id']} · bloc {r.get('block_number','—')}":r for r in receipts}
    selected=st.selectbox("Sélectionner un certificat",list(ids))
    item=ids[selected]
    public=item.get("public_inputs_json") or {}
    with st.container(border=True):
        st.write("**Nature :** "+("Démonstration synthétique" if public.get("synthetic") is True else "Reçu enregistré (nature à vérifier)"))
        st.write("**Transaction :**",item.get("tx_hash","—"))
        st.write("**Commitment :**",item.get("zk_commitment_hash","—"))
        st.caption("Le statut enregistré ne remplace pas une vérification cryptographique actuelle.")
    if st.button("Vérifier maintenant sur Anvil",type="primary",use_container_width=True):
        with st.spinner("Contrôle du reçu et du contrat…"):
            result=call("GET",f"/api/v1/zk-receipts/{item['id']}/verify/",timeout=60)
        if result and result.get("verified") is True:
            st.success("Commitment, transaction, contrat et certificat sur la chaîne vérifiés.")
            r=result.get("receipt") or {}
            a,b,c=st.columns(3)
            a.metric("Bloc confirmé",str(r.get("block_number","—")))
            b.metric("Gas utilisé",str(r.get("gas_used","—")))
            c.metric("Vérification", "Réussie")
            with st.expander("Informations techniques du certificat"):
                st.json(r)
        elif result:
            st.error("La preuve n'a pas pu être confirmée.")
    st.caption("Commitment cryptographique, pas une preuve ZK complète ni une garantie d’authenticité physique.")


def notification_page():
    st.header("Centre de notifications")
    st.caption("Alertes locales persistantes, accessibles aux administrateurs nationaux autorisés.")
    if st.button("Actualiser les notifications"):
        st.rerun()
    rows = call("GET", "/api/v1/notifications/")
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    elif rows == []:
        st.info("Aucune notification reçue.")


LIVE_PAGES = {
    "Governorate map": map_page,
    "Live temperatures": temperature_page,
    "Live stream (SSE)": stream_page,
    "Darja agent console": agent_page,
    "Agent traces": trace_page,
    "Receipt verifier": receipt_page,
    "Notifications": notification_page,
}


def render(name):
    if "token" not in st.session_state:
        st.info("Connectez-vous depuis le menu latéral pour consulter les données autorisées.")
        return
    LIVE_PAGES[name]()
