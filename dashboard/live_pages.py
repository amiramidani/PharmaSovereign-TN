"""Week 4 live pages. All data goes through the backend, so its role rules apply."""

import json
import os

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
    except requests.RequestException:
        st.error("Backend unavailable.")
        return None
    if r.status_code == 401:
        st.session_state.pop("token", None)
        st.error("Invalid credentials or expired session. Please sign in again.")
        return None
    if r.status_code == 403:
        st.warning("Access denied: your role does not allow this operation.")
        return None
    if r.status_code >= 400:
        st.error(f"Request failed (HTTP {r.status_code}).")
        return None
    try:
        return r.json()
    except ValueError:
        st.error("Invalid backend response.")
        return None


def login_box():
    with st.sidebar:
        st.divider()
        if "token" in st.session_state:
            st.success(f"Signed in: {st.session_state.username}")
            if st.button("Sign out"):
                st.session_state.clear()
                st.rerun()
            return
        with st.form("login"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in"):
                data = call("POST", "/api/auth/login/",
                            json={"username": username, "password": password})
                if data:
                    st.session_state.token = data["access"]
                    st.session_state.username = username
                    st.rerun()


def region_filter(rows, key):
    regions = sorted({r["governorate"] for r in rows})
    chosen = st.multiselect("Governorates", regions, default=regions, key=key)
    return [r for r in rows if r["governorate"] in chosen]


def map_page():
    st.header("Governorate map")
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
        st.info("No pharmacy available for this selection.")
        return
    df = pd.DataFrame(rows)
    fig = go.Figure(go.Scattermap(
        lat=df.lat, lon=df.lon, mode="markers+text", text=df.governorate,
        textposition="top right",
        marker={"size": 18, "color": ["#d62728" if c else "#2ca02c" for c in df.critical]},
        customdata=df[["pharmacies", "batches", "anomalies", "critical"]],
        hovertemplate="%{text}<br>Pharmacies: %{customdata[0]}<br>Batches: %{customdata[1]}"
                      "<br>Anomalies: %{customdata[2]}<br>Critical: %{customdata[3]}<extra></extra>",
    ))
    fig.update_layout(
        map={"style": "open-street-map", "center": {"lat": 34.9, "lon": 9.8}, "zoom": 5},
        height=560, margin={"l": 0, "r": 0, "t": 0, "b": 0},
    )
    st.plotly_chart(fig)
    st.caption("Red: at least one recorded critical event. Green: none. Synthetic data.")
    st.dataframe(df.drop(columns=["lat", "lon"]), hide_index=True)


@st.fragment(run_every="10s")
def temperature_view(batch_id):
    readings = call("GET", f"/api/v1/readings/?batch={batch_id}")
    events = call("GET", f"/api/v1/anomalies/?batch={batch_id}")
    if readings is None or events is None:
        return
    if not readings:
        st.info("No temperature reading for this batch.")
        return
    df = pd.DataFrame(readings)
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="ISO8601")
    df = df.sort_values("timestamp")
    c1, c2, c3 = st.columns(3)
    c1.metric("Readings", len(df))
    c2.metric("Latest temperature", f"{df.temperature_c.iloc[-1]:.2f} °C")
    c3.metric("Recorded events", len(events))
    fig = px.line(df, x="timestamp", y="temperature_c")
    fig.add_hrect(y0=2, y1=8, fillcolor="green", opacity=0.12, line_width=0)
    flagged = {e["source_reading"] for e in events}
    marked = df[df.id.isin(flagged)]
    fig.add_scatter(x=marked.timestamp, y=marked.temperature_c, mode="markers",
                    name="Anomaly", marker={"color": "red", "size": 9})
    st.plotly_chart(fig)
    if events:
        st.dataframe(pd.DataFrame(events)[
            ["detected_at", "anomaly_type", "severity", "detection_method"]
        ], hide_index=True)


def temperature_page():
    st.header("Live temperatures and anomalies")
    st.caption("Refreshed every 10 seconds (polling).")
    batches = call("GET", "/api/v1/batches/")
    if not batches:
        return
    labels = {f"{b['lot_number']} ({b['assigned_governorate']})": b["id"] for b in batches}
    temperature_view(labels[st.selectbox("Batch", list(labels))])


def stream_page():
    st.header("Live event stream (SSE)")
    st.caption("Listens to /api/v1/stream/ for 90 seconds. Start the sensor stream after clicking.")
    if not st.button("Listen"):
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
                        status.info("Connected. Waiting for events...")
                    if name == "end":
                        status.success("Stream finished.")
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
        st.error("Stream interrupted.")


def agent_page():
    st.header("Darja agent console")
    with st.form("agent"):
        text = st.text_area("Request", value="Fama na9s fel dwa fi Tunis?", max_chars=2000)
        submitted = st.form_submit_button("Send to agent")
    if submitted:
        with st.spinner("Agent running (the first call can be slow)..."):
            data = call("POST", "/api/v1/darja-intent/", timeout=300, json={"text": text})
        if data:
            st.session_state.last_run = data
    data = st.session_state.get("last_run")
    if not data:
        return
    st.subheader(f"Status: {data['status']}")
    st.write(data["recommendation"])
    st.markdown("**1. Parsed intent**")
    st.json(data["parsed_intent"])
    st.markdown("**2. MCP tools invoked**")
    st.json(data["mcp_tools_invoked"])
    st.markdown("**3. Analysis**")
    st.json(data["analysis"])
    st.markdown("**4. Policy gate**")
    st.json(data["policy"])
    st.caption(f"Execution {data['execution_id']} | action executed: {data['action_executed']}")


TRACE_QUERY = """
query { pharmacyNodes { name governorate batches { lotNumber anomalies {
  id anomalyType severity detectedAt
  agentExecutions { id threadId triggerSource finalRecommendation createdAt }
} } } }
"""


def trace_page():
    st.header("Agent trace inspector")
    st.caption("Anomaly-triggered executions, read through GraphQL (latest 10 events per batch).")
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
        st.info("No agent trace visible for your role.")


def rpc(method, params):
    r = requests.post(RPC, timeout=10, json={
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    r.raise_for_status()
    body = r.json()
    if "error" in body:
        raise ValueError("RPC error")
    return body["result"]


def receipt_page():
    st.header("Blockchain receipt verifier")
    receipts = call("GET", "/api/v1/zk-receipts/")
    if receipts:
        st.dataframe(pd.DataFrame(receipts).drop(columns=["public_inputs_json"]), hide_index=True)
    elif receipts == []:
        st.info("No receipt recorded in the database yet.")
    else:
        return
    tx = st.text_input("Transaction hash").strip()
    if not st.button("Check on local chain"):
        return
    if len(tx) != 66 or not tx.startswith("0x"):
        st.error("Expected 0x followed by 64 hexadecimal characters.")
        return
    try:
        result = rpc("eth_getTransactionReceipt", [tx])
    except (requests.RequestException, ValueError, KeyError):
        st.error("Local blockchain unavailable or invalid hash.")
        return
    if result is None:
        st.warning("Transaction not found on the local chain.")
        return
    if result["status"] == "0x1":
        st.success("Transaction mined successfully.")
    else:
        st.error("Transaction reverted.")
    st.write({"block": int(result["blockNumber"], 16), "gas used": int(result["gasUsed"], 16),
              "contract": result["to"] or result["contractAddress"]})
    st.caption("This confirms the transaction status only. It is not a zero-knowledge proof.")


LIVE_PAGES = {
    "Governorate map": map_page,
    "Live temperatures": temperature_page,
    "Live stream (SSE)": stream_page,
    "Darja agent console": agent_page,
    "Agent traces": trace_page,
    "Receipt verifier": receipt_page,
}


def render(name):
    if "token" not in st.session_state:
        st.info("Sign in from the sidebar to see live data.")
        return
    LIVE_PAGES[name]()
