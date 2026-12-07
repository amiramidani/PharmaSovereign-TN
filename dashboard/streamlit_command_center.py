"""PharmaSovereign-TN - command center."""

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "dashboard"))

from live_pages import LIVE_PAGES, login_box, render

from tunisovereign_core.pharma_darja import (
    DarjaPharmaIntentParserSkill,
)

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

st.set_page_config(
    page_title="PharmaSovereign-TN",
    page_icon="💊",
    layout="wide",
)

st.title("PharmaSovereign-TN")

st.caption(
    "ISG Tunis | DS2 2026-2027 | Track 2"
)

st.info(
    "Pharmaceutical monitoring, agent and "
    "blockchain command center."
)

st.warning(
    "The evaluation datasets are synthetic. "
    "Results do not represent current real-world medicine shortages."
)


def read_json(name):

    path = REPORTS / name

    if not path.is_file():
        return None

    with path.open(encoding="utf-8") as f:
        return json.load(f)


def show_figure(name, caption):

    path = FIGURES / name

    if path.is_file():
        st.image(str(path), caption=caption)
    else:
        st.warning("Figure unavailable: " + name)


def show_table(name):

    path = REPORTS / name

    if path.is_file():
        st.dataframe(
            pd.read_csv(path),
            use_container_width=True,
        )


pages = [
    "Overview",
    "Cold-chain monitoring",
    "Inventory and shortages",
    "Darja intent parser",
    "Technical architecture",
]

page = st.sidebar.radio("Navigation", pages + list(LIVE_PAGES))
login_box()

if page in LIVE_PAGES:

    render(page)

elif page == "Overview":

    st.header("Project overview")

    st.write(
        "Pharmaceutical traceability, temperature "
        "monitoring and shortage forecasting."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Synthetic inventory records", "109,500")
    c2.metric("Medicine identifiers", "30")
    c3.metric("Pharmacy nodes", "5")

    summary = read_json(
        "shortage_test_summary.json"
    )

    if summary:

        metrics = summary["selected_metrics"]
        demand = summary["demand_forecast_metrics"]

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Shortage F1-score",
            f"{metrics['f1_score'] * 100:.2f}%",
        )

        c2.metric(
            "Demand WAPE",
            f"{demand['wape_pct']:.2f}%",
        )

        c3.metric(
            "Forecast horizon",
            f"{summary['horizon_hours']} hours",
        )

    st.subheader("Completed components")

    st.markdown(
        "- Django REST and GraphQL\n"
        "- PostgreSQL and Redis\n"
        "- Signed gRPC telemetry\n"
        "- Pharmaceutical machine learning\n"
        "- FastMCP tools and resources\n"
        "- Pharmaceutical Agent Skills"
    )

elif page == "Cold-chain monitoring":

    st.header("Cold-chain monitoring")

    st.caption(
        "Saved offline evaluations. "
        "No model is retrained by this dashboard."
    )

    show_figure(
        "01_detection_comparison.png",
        "Anomaly detection method comparison",
    )

    show_figure(
        "02_confusion_matrix.png",
        "Final anomaly classification results",
    )

    show_figure(
        "03_anomaly_recall.png",
        "Detection performance by anomaly category",
    )

    show_figure(
        "04_forecasting_errors.png",
        "Temperature forecasting errors",
    )

    show_table("detection_comparison.csv")

elif page == "Inventory and shortages":

    st.header("Inventory and shortage forecasting")

    summary = read_json(
        "shortage_test_summary.json"
    )

    if summary:

        metrics = summary["selected_metrics"]

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Precision",
            f"{metrics['precision'] * 100:.2f}%",
        )

        c2.metric(
            "Recall",
            f"{metrics['recall'] * 100:.2f}%",
        )

        c3.metric(
            "F1-score",
            f"{metrics['f1_score'] * 100:.2f}%",
        )

        st.write(
            "Evaluation observations:",
            summary["observations"],
        )

        st.write(
            "Scenario:",
            summary["scenario"],
        )

        st.write(
            "Model:",
            summary["selected_demand_method"],
        )

    show_table("shortage_test_comparison.csv")

    for name, caption in [
        (
            "05_inventory_shortage_regions.png",
            "Synthetic shortages by region",
        ),
        (
            "06_inventory_medicines_at_risk.png",
            "Medicine identifiers at risk",
        ),
        (
            "07_inventory_monthly_shortages.png",
            "Monthly shortages",
        ),
        (
            "08_inventory_demand_supply.png",
            "Demand and supply",
        ),
        (
            "09_inventory_time_series.png",
            "Inventory time series",
        ),
        (
            "10_shortage_model_comparison.png",
            "Shortage model comparison",
        ),
        (
            "11_shortage_confusion_matrix.png",
            "Shortage confusion matrix",
        ),
        (
            "12_shortage_deficit_errors.png",
            "Deficit estimation errors",
        ),
        (
            "13_inventory_demand_forecast.png",
            "Demand forecasting",
        ),
        (
            "14_shortage_validation_vs_test.png",
            "Validation and final test performance",
        ),
    ]:
        show_figure(name, caption)

elif page == "Darja intent parser":

    st.header("Pharmaceutical Darja parser")

    st.caption(
        "Local rule-based demonstration. "
        "No database write, inventory transfer "
        "or blockchain transaction is performed."
    )

    with st.form("darja_form"):

        text = st.text_area(
            "Enter a pharmaceutical request",
            value="Choufli stock mta3 dwa",
            max_chars=2000,
        )

        submitted = st.form_submit_button(
            "Analyze intent"
        )

    if submitted:

        try:

            result = (
                DarjaPharmaIntentParserSkill()
                .execute(text)
            )

            st.json(result)

            if result["requires_clarification"]:
                st.warning(
                    "Additional information is required."
                )

        except ValueError as exc:
            st.error(str(exc))

elif page == "Technical architecture":

    st.header("Technical architecture")

    st.markdown(
        "### Backend\n"
        "- Django 6 and PostgreSQL\n"
        "- JWT role-based access\n"
        "- REST and GraphQL APIs\n"
        "- HMAC authenticated gRPC telemetry\n\n"
        "### Machine learning\n"
        "- IsolationForest and rolling Z-score\n"
        "- Hybrid thermal anomaly detection\n"
        "- Temperature forecasting\n"
        "- 24-hour pharmaceutical demand forecasting\n\n"
        "### MCP tools\n"
        "- get_medicine_stock\n"
        "- forecast_medicine_shortage\n"
        "- verify_medicine_batch\n"
        "- get_cold_chain_alerts\n"
        "- get_critical_shortages\n\n"
        "### Agent and blockchain\n"
        "- LangGraph agent with local LLM and policy gate\n"
        "- Local Anvil ledger"
    )
