"""Application Interactive de Démonstration Décisionnelle (Streamlit).

Outil d'Aide à la Décision pour l'Implantation Optimale de Bornes IRVE.
Combine le scoring multicritère TOPSIS et l'optimisation combinatoire PLNE (Sac à dos).
Pour la soutenance orale (Démonstration Live de 10 min).
"""

import os
import streamlit as st
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium

from src.data_loader import load_clean_data, aggregate_by_commune
from src.topsis import evaluate_candidate_zones
from src.optimizer import BudgetOptimizer

st.set_page_config(
    page_title="Système Décisionnel IRVE (R5.C.06)",
    page_icon="⚡",
    layout="wide"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIG_DIR = os.path.join(BASE_DIR, "report", "figures")


@st.cache_data
def get_cleaned_data():
    return load_clean_data()


def main():
    st.title("⚡ Système Décisionnel d'Implantation Optimale de Bornes IRVE")
    st.markdown(
        """
        **Mini-Projet R5.C.06 - Exploitation de bases de données**  
        *Modèle décisionnel mathématique (Hors Machine Learning) : Couplage TOPSIS & Programmation Linéaire (PLNE).*
        """
    )

    with st.spinner("Chargement des données nationales IRVE..."):
        clean_df = get_cleaned_data()

    # --- BARRE LATÉRALE : PARAMÈTRES DÉCISIONNELS ---
    st.sidebar.header("🎯 Paramètres Décisionnels")

    # 1. Sélection géographique
    dept_list = sorted([d for d in clean_df["departement"].unique() if d != "99"])
    dept_options = ["Tous (France entière)"] + dept_list
    selected_dept = st.sidebar.selectbox("Périmètre Territorial :", dept_options, index=1)

    if selected_dept != "Tous (France entière)":
        filtered_df = clean_df[clean_df["departement"] == selected_dept].copy()
    else:
        filtered_df = clean_df.copy()

    communes_df = aggregate_by_commune(filtered_df)

    # 2. Poids des critères TOPSIS
    st.sidebar.subheader("⚖️ Pondération des Critères (TOPSIS)")
    st.sidebar.caption("Ajustez l'importance relative de chaque critère politique :")
    w_pdc = st.sidebar.slider("Besoin en points de charge", 0.0, 1.0, 0.30, 0.05)
    w_p = st.sidebar.slider("Besoin en puissance électrique", 0.0, 1.0, 0.35, 0.05)
    w_rapide = st.sidebar.slider("Déficit en recharge rapide (> 22kW)", 0.0, 1.0, 0.20, 0.05)
    w_247 = st.sidebar.slider("Déficit d'accessibilité 24/7", 0.0, 1.0, 0.15, 0.05)

    custom_weights = {
        "besoin_points_charge": w_pdc,
        "besoin_puissance": w_p,
        "deficit_recharge_rapide": w_rapide,
        "deficit_24_7": w_247,
    }

    # 3. Contrainte Budgétaire (PLNE)
    st.sidebar.subheader("💰 Contrainte Budgétaire (PLNE)")
    default_budget = min(1000000.0, max(100000.0, len(communes_df) * 8000.0))
    budget_input = st.sidebar.number_input(
        "Enveloppe financière disponible (€) :",
        min_value=20000.0,
        max_value=20000000.0,
        value=float(default_budget),
        step=20000.0
    )
    cost_per_station = st.sidebar.number_input(
        "Coût de base par station (€) :",
        min_value=5000.0,
        max_value=100000.0,
        value=20000.0,
        step=2000.0
    )

    # --- CALCULS MODÈLE ---
    ranked_df = evaluate_candidate_zones(communes_df, custom_weights=custom_weights)
    optimizer = BudgetOptimizer(budget=budget_input, default_cost_per_station=cost_per_station)
    selected_df, stats = optimizer.optimize(ranked_df)

    # --- AFFICHAGE DES RÉSULTATS ---
    st.markdown("### 📌 Synthèse de la Décision Optimale")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Zones Candidates", f"{len(communes_df):,}")
    col2.metric("Implantations Retenues", f"{stats['nb_stations_selectionnees']} communes")
    col3.metric("Budget Investi", f"{stats['budget_consomme']:,.0f} €", f"Reliquat: {stats['reliquat_budget']:,.0f} €")
    col4.metric("Utilité Collective Maximisée", f"{stats['utilite_totale_obtenue']:.2f}")

    # --- ONGLETS DÉTAILLÉS ---
    tab_map, tab_topsis, tab_eda = st.tabs(["🗺️ Cartographie des Décisions", "📋 Classement TOPSIS & Détails", "📊 Analyse Exploratoire"])

    with tab_map:
        st.subheader("Cartographie des implantations sélectionnées par le solveur")
        if not selected_df.empty:
            mean_lat = selected_df["latitude"].mean()
            mean_lon = selected_df["longitude"].mean()
            m = folium.Map(location=[mean_lat, mean_lon], zoom_start=9 if selected_dept != "Tous (France entière)" else 6)

            for _, row in selected_df.iterrows():
                popup_text = f"""
                <b>Commune :</b> {row['code_insee_commune']}<br>
                <b>Score TOPSIS :</b> {row['topsis_score']:.4f}<br>
                <b>Rang :</b> {row['topsis_rank']}<br>
                <b>Coût estimé :</b> {row['cout_estime_euros']:,.0f} €<br>
                <b>PDC existants :</b> {row['total_pdc']}<br>
                <b>Puis. existante :</b> {row['puissance_totale_kw']} kW
                """
                folium.Marker(
                    location=[row["latitude"], row["longitude"]],
                    popup=popup_text,
                    tooltip=f"Commune {row['code_insee_commune']} (Score: {row['topsis_score']:.2f})",
                    icon=folium.Icon(color="green", icon="bolt", prefix="fa")
                ).add_to(m)

            st_folium(m, width="100%", height=550)
        else:
            st.warning("Le budget alloué est insuffisant pour implanter une première station.")

    with tab_topsis:
        st.subheader("Détail du Classement Décisionnel")
        cols_to_show = [
            "topsis_rank", "code_insee_commune", "topsis_score",
            "cout_estime_euros", "retenu_pour_implantation",
            "total_pdc", "puissance_totale_kw", "part_rapide", "part_24_7"
        ]
        st.dataframe(
            ranked_df[cols_to_show].rename(columns={
                "topsis_rank": "Rang",
                "code_insee_commune": "Code INSEE",
                "topsis_score": "Score TOPSIS",
                "cout_estime_euros": "Coût Estimé (€)",
                "retenu_pour_implantation": "Retenu (PLNE)",
                "total_pdc": "PDC Actuels",
                "puissance_totale_kw": "Puissance (kW)",
                "part_rapide": "Part Rapide",
                "part_24_7": "Part 24/7"
            }),
            use_container_width=True,
            height=450
        )

    with tab_eda:
        st.subheader("Visualisations Statistiques du Réseau IRVE (Rapport)")
        fig_cols = st.columns(2)
        fig1_path = os.path.join(FIG_DIR, "fig1_distribution_puissance.png")
        fig2_path = os.path.join(FIG_DIR, "fig2_repartition_categories.png")
        fig3_path = os.path.join(FIG_DIR, "fig3_top_departements.png")
        fig4_path = os.path.join(FIG_DIR, "fig4_matrice_correlation.png")

        if os.path.exists(fig1_path):
            fig_cols[0].image(fig1_path, use_container_width=True)
        if os.path.exists(fig2_path):
            fig_cols[1].image(fig2_path, use_container_width=True)
        if os.path.exists(fig3_path):
            fig_cols[0].image(fig3_path, use_container_width=True)
        if os.path.exists(fig4_path):
            fig_cols[1].image(fig4_path, use_container_width=True)


if __name__ == "__main__":
    main()
