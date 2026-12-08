"""PharmaSovereign-TN: operational command centre, with offline evaluation separated."""
import json
import sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "dashboard"))
from live_pages import login_box, render
REPORTS = ROOT / "reports"
st.set_page_config(page_title="PharmaSovereign-TN", page_icon="💊", layout="wide", initial_sidebar_state="expanded")
st.markdown(r"""<style>
.stApp {background:#F1F9F6;}
[data-testid="stHeader"] {background:rgba(241,249,246,.97);}
[data-testid="stSidebar"] {background:#E3F4ED;border-right:1px solid #C9E5D9;}
[data-testid="stSidebar"] [role="radiogroup"] label {border-radius:12px;padding:7px 9px;margin:2px 0;}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {background:#BCE5D4;}
.block-container {max-width:1260px;padding-top:5rem;padding-bottom:3rem;}
.pharma-hero {background:linear-gradient(110deg,#087B67 0%,#10A78C 100%);border:1px solid #087B67;border-radius:24px;padding:22px 26px;margin-bottom:18px;}
.pharma-hero h1 {color:#FFFFFF;font-size:clamp(1.9rem,4vw,2.9rem);line-height:1.15;margin:8px 0;}
.pharma-hero p {color:#E5FFF4;font-size:1rem;margin:0;}
.pharma-kicker {color:#D8FFF0;font-size:.8rem;letter-spacing:.12em;font-weight:700;}
[data-testid="stMetric"] {background:#FFFFFF;border:1px solid #BFDCD1;border-radius:18px;padding:15px 17px;min-height:110px;box-shadow:0 4px 16px #084F3D12;}
[data-testid="stMetricValue"] {font-size:clamp(1.1rem,2.7vw,1.9rem);color:#075A4B;}
[data-testid="stMetricLabel"] {color:#315C55;}
[data-testid="stForm"] {background:#FFFFFF;border:1px solid #BFDCD1;border-radius:18px;padding:18px;}
[data-testid="stExpander"] {background:#FFFFFF;border:1px solid #BFDCD1;border-radius:14px;}
[data-testid="stDataFrame"] {border-radius:12px;overflow:hidden;}
.stButton button,.stFormSubmitButton button {border-radius:12px;font-weight:600;}
.pharma-note {background:#FFF4E4;color:#62491D;border:1px solid #F2DFC4;border-radius:13px;padding:12px 16px;margin-bottom:14px;font-size:.92rem;}
[data-testid="stMetric"] {min-height:95px;background:linear-gradient(135deg,#FFFFFF,#E8F7EF);}
[data-testid="stMetric"]:nth-child(3n+2) {background:#D8F0E4;}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:8px 10px;}
[data-testid="stSidebar"] [data-testid="stRadio"] {margin-top:8px;}
.pharma-strip {font-size:.8rem;color:#156B5E;letter-spacing:.1em;font-weight:700;border-bottom:1px solid #CBE4DA;padding:0 0 10px;margin-bottom:12px;}
.pharma-note {font-size:.85rem;}
@media(max-width:760px){.block-container{padding-left:1.1rem;padding-right:1.1rem;padding-top:4.4rem}.pharma-hero{padding:18px}.pharma-hero h1{font-size:1.8rem}}

.pharma-hero {position:relative;overflow:hidden;box-shadow:0 10px 26px #087B6726;padding:32px 30px;}
.pharma-hero::after {content:"+";position:absolute;right:24px;top:-50px;font-size:220px;line-height:1;color:#FFFFFF18;font-weight:800;pointer-events:none;}
.pharma-hero h1,.pharma-hero p,.pharma-kicker {position:relative;z-index:1;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#C3EAD7;border-left:4px solid #087B67;font-weight:700;}
[data-testid="stMetric"] {border-top:4px solid #13A184;box-shadow:0 5px 16px #084F3D13;}
.stButton button[kind="primary"],.stFormSubmitButton button[kind="primary"] {background:#087B67;border-color:#087B67;color:white;}
.stButton button[kind="primary"]:hover,.stFormSubmitButton button[kind="primary"]:hover {background:#056353;border-color:#056353;color:white;}
.pharma-module {display:flex;gap:13px;align-items:center;margin-bottom:9px;}
.pharma-icon {width:46px;height:46px;border-radius:14px;display:grid;place-items:center;font-size:24px;flex-shrink:0;}
.pharma-module-title {font-size:1.13rem;color:#15473C;font-weight:750;}
.pharma-tag {display:inline-block;background:#D5F4E4;color:#075A4B;border:1px solid #ACDDC7;padding:4px 10px;border-radius:999px;font-size:.78rem;font-weight:700;margin:6px 6px 0 0;}
.pharma-brand {background:#075C4D;color:white;padding:17px 14px;border-radius:16px;font-weight:800;font-size:1.1rem;line-height:1.4;margin-bottom:12px;}
.pharma-brand small {color:#B8F1DC;font-size:.72rem;letter-spacing:.08em;}
</style>""", unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def read_report(name, version):
    path = REPORTS / name
    if name.endswith(".json"):
        return json.loads(path.read_text(encoding="utf-8"))
    return pd.read_csv(path, dtype={"gtin": str})

def report(name):
    path = REPORTS / name
    if not path.is_file():
        return None
    return read_report(name, path.stat().st_mtime_ns)

def chart(fig):
    fig.update_layout(height=330, margin=dict(l=10,r=10,t=15,b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#173E36")
    st.plotly_chart(fig, use_container_width=True)

def go(page):
    st.session_state["workspace_page"] = page

nav = {
    "Overview":"Accueil",
    "Inventory and shortages":"Stocks & pénuries",
    "Live temperatures":"Chaîne du froid",
    "Governorate map":"Carte de surveillance",
    "Live stream (SSE)":"Flux temps réel",
    "Darja agent console":"Assistant pharmaceutique",
    "Agent traces":"Historique de l’agent",
    "Receipt verifier":"Traçabilité blockchain",
    "Notifications":"Centre d’alertes",
    "Cold-chain monitoring":"Qualité des modèles",
}
st.sidebar.markdown('<div class="pharma-brand">✚ PharmaSovereign<br><small>VEILLE PHARMACEUTIQUE · TN</small></div>',unsafe_allow_html=True)
if st.session_state.get("workspace_page") not in nav:
    st.session_state["workspace_page"] = "Overview"
page = st.sidebar.radio("Espace de travail", list(nav), format_func=nav.get, key="workspace_page")
login_box()
st.markdown('<div class="pharma-strip">PHARMASOVEREIGN-TN &nbsp; / &nbsp; CENTRE DE VEILLE</div>',unsafe_allow_html=True)

if page == "Overview":
    st.markdown('<div class="pharma-hero"><div class="pharma-kicker">ISG TUNIS · DS2 · TRACK 2</div><h1>PharmaSovereign-TN</h1><p>Anticiper les pénuries. Surveiller la qualité. Protéger la traçabilité.</p><div class="pharma-tag">✚ Santé &amp; médicaments</div><div class="pharma-tag">IA locale</div><div class="pharma-tag">Traçabilité numérique</div></div>',unsafe_allow_html=True)
    st.caption("Prototype universitaire · données synthétiques, pas de stocks nationaux réels.")
    st.subheader("Votre espace de surveillance")
    items=[("Inventory and shortages","Stocks & pénuries","Identifier les médicaments et établissements à risque.","💊","#CBEDE0"),("Live temperatures","Chaîne du froid","Suivre les températures et les écarts enregistrés.","🌡️","#CFE9FA"),("Darja agent console","Assistant pharmaceutique","Darja, français et anglais · consulter les données.","✚","#DDECC7"),("Receipt verifier","Traçabilité blockchain","Vérifier les engagements cryptographiques.","🔐","#FDE2B9"),("Governorate map","Carte de surveillance","Explorer les gouvernorats et les alertes.","📍","#C8EAE7"),("Notifications","Centre d’alertes","Consulter les notifications transmises par n8n.","🔔","#FADDD9")]
    for i in range(0,len(items),2):
        for col,(key,title,desc,icon,color) in zip(st.columns(2),items[i:i+2]):
            with col:
                with st.container(border=True):
                    st.markdown(f'<div class="pharma-module"><span class="pharma-icon" style="background:{color}">{icon}</span><span class="pharma-module-title">{title}</span></div>',unsafe_allow_html=True)
                    st.write(desc)
                    st.button("Ouvrir",key="home_"+key,on_click=go,args=(key,),use_container_width=True)
    with st.expander("Indicateurs de référence du projet (évaluation hors ligne)"):
        s=report("shortage_test_summary.json")
        if s:
            a,b,c=st.columns(3)
            a.metric("F1 pénurie",f"{s['selected_metrics']['f1_score']:.2%}")
            b.metric("WAPE demande",f"{s['demand_forecast_metrics']['wape_pct']:.2f}%")
            c.metric("Horizon",f"{s['horizon_hours']} h")
        st.caption("Résultats de test, non indicateurs de disponibilité actuelle.")
elif page == "Inventory and shortages":
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from prospective_inventory import compute
    st.header("Stocks & pénuries")
    mode = st.radio("Mode de consultation", ["Simulation prospective à J+1", "Évaluation historique (2025)"], horizontal=True)
    if mode == "Simulation prospective à J+1":
        today = datetime.now(ZoneInfo("Africa/Tunis")).date()
        a,b = st.columns(2)
        a.metric("Situation simulée", today.strftime("%d/%m/%Y"))
        b.metric("Prévision pour demain", (today+timedelta(days=1)).strftime("%d/%m/%Y"))
        st.info("Scénario synthétique : 60 jours de demande simulée par rééchantillonnage historique selon le jour de la semaine, gestion simulée des stocks et prédiction réelle avec le modèle entraîné. Aucun stock national réel ; aucun réapprovisionnement futur confirmé.")
        @st.cache_data(show_spinner=False, max_entries=4)
        def prospective(ref, source_version, model_version):
            return compute(ROOT, ref)
        try:
            with st.spinner("Calcul des prévisions à J+1…"):
                df = prospective(today, (ROOT/"data/pharma_inventory.csv").stat().st_mtime_ns, (ROOT/"artifacts/pharma_demand_forecast.joblib").stat().st_mtime_ns)
            st.caption(f"Modèle entraîné : {df.model.iloc[0]} · Simulation reproductible par date · Lecture seule")
        except Exception:
            st.error("La simulation prospective n’a pas pu être calculée. Consultez les journaux du dashboard.")
            import logging
            logging.exception("Prospective synthetic forecast failed")
            df = None
    else:
        st.caption("Évaluation historique du jeu de test · horizon 24 h · données synthétiques.")
        df=report("shortage_test_predictions.csv")
    if df is None or df.empty:
        st.info("Rapport d’évaluation non disponible.")
    else:
        left,right=st.columns(2)
        regions=sorted(df.governorate.dropna().unique().tolist())
        region=left.selectbox("Gouvernorat",["Tous",*regions])
        selection=df if region=="Tous" else df[df.governorate==region]
        dates=sorted(selection.date.dropna().unique().tolist(),reverse=True)
        if dates:
            date=right.selectbox("Date cible",dates)
            day=selection[selection.date==date]
            risk=day[day.predicted_shortage==1].sort_values("forecasted_deficit_24h",ascending=False)
            c1,c2,c3=st.columns(3)
            c1.metric("Séries analysées",len(day))
            c2.metric("Séries à risque",len(risk))
            c3.metric("Déficit prévu (unités)",f"{risk.forecasted_deficit_24h.sum():,.0f}")
            st.subheader("Priorités de réapprovisionnement")
            if risk.empty:
                st.info("Aucun risque prévu dans cette sélection.")
            else:
                by_region=risk.groupby("governorate",as_index=False).forecasted_deficit_24h.sum()
                chart(px.bar(by_region,x="governorate",y="forecasted_deficit_24h",color_discrete_sequence=["#0D9B81"],labels={"governorate":"Gouvernorat","forecasted_deficit_24h":"Unités de déficit prévu"}))
                cols={"pharmacy_node":"Établissement","governorate":"Gouvernorat","gtin":"GTIN","available_stock":"Stock disponible","predicted_demand":"Demande prévue","forecasted_deficit_24h":"Déficit prévu"}
                st.dataframe(risk[list(cols)].rename(columns=cols),hide_index=True,use_container_width=True,height=350)
            st.caption("Prévisions synthétiques : une validation humaine reste indispensable.")
    st.button("Poser une question à l’assistant sur les données historiques",on_click=go,args=("Darja agent console",),type="primary")
    st.caption("L’assistant conserve son historique PostgreSQL de 2025 ; cette simulation prospective indépendante n’est pas injectée dans ses données.")
    with st.expander("Performance du modèle de pénurie"):
        s=report("shortage_test_summary.json")
        if s:
            m=s["selected_metrics"]
            a,b,c=st.columns(3)
            a.metric("Précision",f"{m['precision']:.2%}")
            b.metric("Rappel",f"{m['recall']:.2%}")
            c.metric("F1",f"{m['f1_score']:.2%}")
            st.caption(f"{s['observations']} observations de test · {s['selected_demand_method']}")
            st.write("La précision mesure la part des alertes correctes ; le rappel mesure la part des pénuries de référence détectées.")
elif page == "Cold-chain monitoring":
    st.header("Qualité des modèles")
    st.caption("Évaluation hors ligne sur données synthétiques · aucun réentraînement dans le dashboard.")
    df=report("final_detection_metrics.csv")
    if df is not None and not df.empty:
        best=df.sort_values("f1_score",ascending=False).iloc[0]
        a,b,c=st.columns(3)
        a.metric("Meilleur F1 détection",f"{best.f1_score:.2%}")
        b.metric("Rappel",f"{best.recall:.2%}")
        c.metric("Précision",f"{best.precision:.2%}")
        st.write("Méthode : "+str(best.method))
        chart(px.bar(df.sort_values("f1_score"),x="f1_score",y="method",orientation="h",color_discrete_sequence=["#2786AE"],labels={"f1_score":"F1-score","method":"Méthode"}))
        with st.expander("Métriques détaillées et matrice de confusion"):
            st.dataframe(df,hide_index=True,use_container_width=True)
            f=REPORTS/"figures"/"02_confusion_matrix.png"
            if f.is_file(): st.image(str(f))
    with st.expander("Erreurs de prévision de température"):
        df=report("final_forecasting_metrics.csv")
        if df is not None: st.dataframe(df,hide_index=True,use_container_width=True)
    st.button("Consulter la chaîne du froid en direct",on_click=go,args=("Live temperatures",))
else:
    render(page)
