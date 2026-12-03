"""Script d'Analyse Exploratoire des Données (EDA) - IRVE.

Génère des statistiques descriptives et des visualisations haute résolution
sauvegardées dans report/figures/ pour le rapport final et les slides.
"""

import os
os.environ["MPLCONFIGDIR"] = "/tmp/matplotlib"
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np

from data_loader import load_raw_data, clean_irve_data, aggregate_by_commune

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG_DIR = os.path.join(BASE_DIR, "report", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# Configuration graphique soignée pour le rapport
plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.size"] = 11


def plot_distribution_puissance(df: pd.DataFrame):
    """Figure 1 : Distribution des puissances nominales."""
    fig, ax = plt.subplots(figsize=(9, 5))
    
    # Filtrer pour lisibilité (les puissances > 300 kW sont rares)
    data = df["puissance_nominale"].clip(upper=350)
    
    sns.histplot(data, bins=40, kde=True, color="#1f77b4", edgecolor="white", ax=ax)
    
    # Repères des puissances standards
    standards = [(7.4, "7.4 kW (Maison/Rue)"), (22.0, "22 kW (Accélérée)"), (50.0, "50 kW (Rapide)"), (150.0, "150 kW (Ultra-rapide)")]
    for val, label in standards:
        ax.axvline(val, color="#d62728", linestyle="--", alpha=0.7)
        ax.text(val + 3, ax.get_ylim()[1] * 0.85, label, rotation=90, color="#d62728", fontsize=9, fontweight="bold")
        
    ax.set_title("Figure 1 : Distribution de la puissance nominale des bornes (kW)", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Puissance nominale (kW)")
    ax.set_ylabel("Nombre de points de recharge")
    
    path = os.path.join(FIG_DIR, "fig1_distribution_puissance.png")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"[EDA] Figure 1 sauvegardée : {path}")


def plot_repartition_categories(df: pd.DataFrame):
    """Figure 2 : Répartition des catégories de recharge."""
    def categorize(p):
        if p <= 22:
            return "Normale (≤ 22 kW)"
        elif p <= 100:
            return "Rapide (22 - 100 kW)"
        else:
            return "Ultra-Rapide (> 100 kW)"

    categories = df["puissance_nominale"].apply(categorize).value_counts()
    
    fig, ax = plt.subplots(figsize=(7, 7))
    colors = ["#4e79a7", "#f28e2b", "#e15759"]
    ax.pie(
        categories,
        labels=categories.index,
        autopct="%1.1f%%",
        startangle=140,
        colors=colors,
        explode=(0.03, 0.05, 0.08),
        wedgeprops={"edgecolor": "white", "linewidth": 2}
    )
    ax.set_title("Figure 2 : Répartition des catégories de recharge en France", fontsize=13, fontweight="bold", pad=12)
    
    path = os.path.join(FIG_DIR, "fig2_repartition_categories.png")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"[EDA] Figure 2 sauvegardée : {path}")


def plot_top_departements(df: pd.DataFrame):
    """Figure 3 : Top 15 départements les mieux équipés."""
    dept_agg = df.groupby("departement").agg(
        nb_pdc=("nbre_pdc", "sum"),
        puissance_totale_mw=("puissance_nominale", lambda x: x.sum() / 1000.0)
    ).sort_values(by="nb_pdc", ascending=False).head(15).reset_index()

    fig, ax1 = plt.subplots(figsize=(11, 5.5))
    
    sns.barplot(data=dept_agg, x="departement", y="nb_pdc", color="#2ca02c", ax=ax1, alpha=0.85)
    ax1.set_title("Figure 3 : Top 15 départements (Nombre de points de charge & Puissance totale en MW)", fontsize=13, fontweight="bold", pad=12)
    ax1.set_xlabel("Département")
    ax1.set_ylabel("Nombre total de points de charge", color="#2ca02c", fontweight="bold")
    
    # Courbe pour la puissance totale en MW
    ax2 = ax1.twinx()
    ax2.plot(range(len(dept_agg)), dept_agg["puissance_totale_mw"], color="#ff7f0e", marker="o", linewidth=2.5)
    ax2.set_ylabel("Puissance cumulée (Mégawatts - MW)", color="#ff7f0e", fontweight="bold")
    ax2.grid(False)

    path = os.path.join(FIG_DIR, "fig3_top_departements.png")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"[EDA] Figure 3 sauvegardée : {path}")


def plot_correlation_matrix(communes_df: pd.DataFrame):
    """Figure 4 : Matrice de corrélation des critères décisionnels."""
    metrics = ["total_pdc", "puissance_moyenne_kw", "part_rapide", "part_24_7", "part_pmr"]
    corr = communes_df[metrics].corr()
    
    fig, ax = plt.subplots(figsize=(7.5, 6))
    labels = ["Total PDC", "Puis. Moyenne (kW)", "Part Rapide", "Part 24/7", "Part PMR"]
    sns.heatmap(corr, annot=True, cmap="coolwarm", fmt=".2f", vmin=-1, vmax=1,
                xticklabels=labels, yticklabels=labels, ax=ax, cbar_kws={"shrink": 0.8})
    ax.set_title("Figure 4 : Corrélations entre les indicateurs communaux", fontsize=13, fontweight="bold", pad=12)
    
    path = os.path.join(FIG_DIR, "fig4_matrice_correlation.png")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f"[EDA] Figure 4 sauvegardée : {path}")


def run_eda():
    print("=== Démarrage de l'Exploration des Données (EDA) ===")
    raw = load_raw_data()
    clean = clean_irve_data(raw)
    communes = aggregate_by_commune(clean)

    print("\n--- Statistiques Clés du Réseau IRVE ---")
    print(f"Total points de charge recensés : {clean['nbre_pdc'].sum():,.0f}")
    print(f"Puissance nominale médiane : {clean['puissance_nominale'].median():.1f} kW")
    print(f"Puissance nominale moyenne : {clean['puissance_nominale'].mean():.1f} kW")
    print(f"Taux de disponibilité 24/7 : {clean['is_24_7'].mean() * 100:.1f} %")
    print(f"Taux d'accessibilité PMR : {clean['is_pmr'].mean() * 100:.1f} %")
    print(f"Nombre de communes équipées : {len(communes):,}")

    plot_distribution_puissance(clean)
    plot_repartition_categories(clean)
    plot_top_departements(clean)
    plot_correlation_matrix(communes)
    print("\n[EDA] Toutes les figures ont été générées avec succès dans report/figures/")


if __name__ == "__main__":
    run_eda()
