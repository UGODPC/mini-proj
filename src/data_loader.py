"""Module de chargement, nettoyage et agrégation des données IRVE.

Ce module prépare les données pour l'analyse exploratoire (EDA)
et pour le modèle décisionnel (TOPSIS et optimisation sous contraintes).
"""

import os
import glob
import pandas as pd
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")


def find_raw_csv_path() -> str:
    """Trouve automatiquement le fichier CSV brut dans data/raw/."""
    candidates = [
        os.path.join(RAW_DIR, "consolidation_transport_irve_statique.csv"),
        os.path.join(RAW_DIR, "irve_statique.csv"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    
    csv_files = glob.glob(os.path.join(RAW_DIR, "*.csv"))
    if csv_files:
        return csv_files[0]
    
    raise FileNotFoundError(f"Aucun fichier CSV trouvé dans {RAW_DIR}")


def load_raw_data(nrows: int = None) -> pd.DataFrame:
    """Charge les données brutes IRVE avec typage optimisé."""
    csv_path = find_raw_csv_path()
    print(f"[DataLoader] Chargement des données depuis : {csv_path}")

    # Colonnes d'intérêt principales
    usecols = [
        "nom_amenageur", "nom_operateur", "nom_station", "adresse_station",
        "code_insee_commune", "puissance_nominale", "nbre_pdc",
        "prise_type_ef", "prise_type_2", "prise_type_combo_ccs", "prise_type_chademo",
        "gratuit", "horaires", "accessibilite_pmr",
        "consolidated_longitude", "consolidated_latitude", "consolidated_is_lon_lat_correct"
    ]

    df = pd.read_csv(
        csv_path,
        usecols=lambda c: c in usecols,
        low_memory=False,
        nrows=nrows
    )
    print(f"[DataLoader] {len(df):,} lignes brutes chargées.")
    return df


def clean_irve_data(df: pd.DataFrame) -> pd.DataFrame:
    """Nettoie et normalise les données brutes."""
    df = df.copy()

    # 1. Nettoyage du code INSEE et extraction du département
    def extract_dept(code) -> str:
        if pd.isna(code):
            return "99"
        code_str = str(code).split(".")[0].strip().zfill(5)
        if code_str.startswith("20"):
            try:
                return "2A" if int(code_str[2:]) <= 199 else "2B"
            except Exception:
                return "2A"
        if code_str.startswith("97"):
            return code_str[:3]
        return code_str[:2]

    df["departement"] = df["code_insee_commune"].apply(extract_dept)

    # 2. Puissance nominale : conversion numérique et filtrage des valeurs aberrantes
    df["puissance_nominale"] = pd.to_numeric(df["puissance_nominale"], errors="coerce")
    # Une borne délivre généralement entre 1 kW et 400 kW
    df["puissance_nominale"] = df["puissance_nominale"].clip(lower=1.0, upper=400.0)
    df["puissance_nominale"] = df["puissance_nominale"].fillna(df["puissance_nominale"].median())

    # 3. Nombre de points de charge (PDC)
    df["nbre_pdc"] = pd.to_numeric(df["nbre_pdc"], errors="coerce").fillna(1).clip(lower=1, upper=50)

    # 4. Coordonnées géographiques valides (France métropolitaine et DROM)
    df["consolidated_longitude"] = pd.to_numeric(df["consolidated_longitude"], errors="coerce")
    df["consolidated_latitude"] = pd.to_numeric(df["consolidated_latitude"], errors="coerce")
    # Filtrer les coordonnées valides
    valid_coords = (
        df["consolidated_longitude"].notna() &
        df["consolidated_latitude"].notna() &
        (df["consolidated_latitude"] > -30) & (df["consolidated_latitude"] < 60)
    )
    df = df[valid_coords].copy()

    # 5. Indicateurs booléens normalisés
    def to_bool(col):
        return col.astype(str).str.strip().str.lower().isin(["true", "1", "t", "vrai", "oui"])

    df["is_gratuit"] = to_bool(df.get("gratuit", False))
    df["is_24_7"] = df.get("horaires", "").astype(str).str.contains("24/7|24h|toujours", case=False, regex=True)
    df["is_pmr"] = df.get("accessibilite_pmr", "").astype(str).str.contains("accessible|pmr|oui|true", case=False, regex=True)
    
    # Types de recharge :
    # Lente/Normale : <= 22 kW
    # Rapide : 22 kW < P <= 100 kW
    # Ultra-rapide : > 100 kW
    df["is_rapide"] = df["puissance_nominale"] > 22.0
    df["is_ultra_rapide"] = df["puissance_nominale"] >= 150.0

    print(f"[DataLoader] Données nettoyées : {len(df):,} enregistrements valides.")
    return df


def aggregate_by_commune(df: pd.DataFrame) -> pd.DataFrame:
    """Agrège les métriques au niveau communal (zones candidates pour TOPSIS)."""
    agg = df.groupby(["code_insee_commune", "departement"]).agg(
        nb_stations=("nom_station", "nunique"),
        total_pdc=("nbre_pdc", "sum"),
        puissance_totale_kw=("puissance_nominale", "sum"),
        puissance_moyenne_kw=("puissance_nominale", "mean"),
        part_rapide=("is_rapide", "mean"),
        part_ultra_rapide=("is_ultra_rapide", "mean"),
        part_24_7=("is_24_7", "mean"),
        part_pmr=("is_pmr", "mean"),
        latitude=("consolidated_latitude", "mean"),
        longitude=("consolidated_longitude", "mean")
    ).reset_index()

    # Arrondis
    agg["puissance_moyenne_kw"] = agg["puissance_moyenne_kw"].round(1)
    agg["puissance_totale_kw"] = agg["puissance_totale_kw"].round(1)
    agg["part_rapide"] = agg["part_rapide"].round(3)
    agg["part_ultra_rapide"] = agg["part_ultra_rapide"].round(3)
    agg["part_24_7"] = agg["part_24_7"].round(3)
    agg["part_pmr"] = agg["part_pmr"].round(3)

    return agg


def process_and_save(target_dept: str = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Exécute tout le pipeline de nettoyage et sauvegarde les données agrégées."""
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    raw_df = load_raw_data()
    clean_df = clean_irve_data(raw_df)

    if target_dept:
        clean_df = clean_df[clean_df["departement"] == str(target_dept)].copy()
        print(f"[DataLoader] Filtrage sur le département {target_dept} : {len(clean_df):,} lignes.")

    communes_df = aggregate_by_commune(clean_df)

    # Sauvegardes
    clean_path = os.path.join(PROCESSED_DIR, "irve_clean.csv")
    communes_path = os.path.join(PROCESSED_DIR, "irve_communes_agg.csv")
    
    # Jeu de données complet nettoyé et fichier agrégé par commune
    clean_df.to_csv(clean_path, index=False)
    communes_df.to_csv(communes_path, index=False)

    print(f"[DataLoader] Fichiers enregistrés dans data/processed/ :")
    print(f" -> {clean_path} ({len(clean_df):,} lignes nettoyées)")
    print(f" -> {communes_path} ({len(communes_df):,} communes répertoriées)")
    return clean_df, communes_df


def load_clean_data() -> pd.DataFrame:
    """Charge directement les données nettoyées depuis data/processed/ (chargement quasi-instantané)."""
    clean_path = os.path.join(PROCESSED_DIR, "irve_clean.csv")
    if os.path.exists(clean_path):
        print(f"[DataLoader] Chargement du fichier nettoyé : {clean_path}")
        return pd.read_csv(clean_path, low_memory=False)
    
    raw = load_raw_data()
    clean = clean_irve_data(raw)
    return clean


def load_communes_agg() -> pd.DataFrame:
    """Charge directement le fichier agrégé par commune depuis data/processed/."""
    communes_path = os.path.join(PROCESSED_DIR, "irve_communes_agg.csv")
    if os.path.exists(communes_path):
        print(f"[DataLoader] Chargement des agrégats communaux : {communes_path}")
        return pd.read_csv(communes_path, low_memory=False)
    
    clean = load_clean_data()
    return aggregate_by_commune(clean)


if __name__ == "__main__":
    process_and_save()
