"""Module d'Aide à la Décision Multicritère : Méthode TOPSIS.

TOPSIS (Technique for Order Preference by Similarity to Ideal Solution)
est une méthode mathématique rigoureuse d'aide à la décision qui classe
des alternatives (ici les communes/zones) selon leur proximité géométrique
avec une solution idéale positive et leur éloignement d'une solution idéale négative.

100% Algorithmique et Mathématique (Hors Machine Learning).
"""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd


class TopsisModel:
    """Modèle décisionnel TOPSIS avec normalisation vectorielle euclidienne."""

    def __init__(self, criteria_weights: Dict[str, float], criteria_beneficial: Dict[str, bool]):
        """
        Initialise le modèle avec les poids et le sens des critères.
        
        Args:
            criteria_weights: Dict {critere: poids} (la somme doit être égale à 1.0)
            criteria_beneficial: Dict {critere: True si à maximiser, False si à minimiser}
        """
        self.criteria = list(criteria_weights.keys())
        # Normalisation automatique des poids pour sommer à 1.0
        total_w = sum(criteria_weights.values())
        self.weights = {k: v / total_w for k, v in criteria_weights.items()}
        self.beneficial = criteria_beneficial

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Applique l'algorithme TOPSIS complet sur un DataFrame de zones candidates.
        
        Retourne une copie du DataFrame enrichie avec :
        - 'ideal_distance_pos' (S_i+)
        - 'ideal_distance_neg' (S_i-)
        - 'topsis_score' (C_i entre 0 et 1)
        - 'topsis_rank' (1 = meilleure opportunité)
        """
        df_res = df.copy()
        
        # 1. Extraction de la matrice de décision X (m lignes, n colonnes)
        X = df_res[self.criteria].to_numpy(dtype=float)
        m, n = X.shape

        # Gestion des divisions par zéro si une colonne est nulle
        col_norms = np.sqrt(np.sum(X**2, axis=0))
        col_norms[col_norms == 0] = 1e-9

        # 2. Normalisation vectorielle R
        R = X / col_norms

        # 3. Matrice pondérée V
        W_vec = np.array([self.weights[c] for c in self.criteria])
        V = R * W_vec

        # 4. Identification des solutions idéales A+ et A-
        v_plus = np.zeros(n)
        v_minus = np.zeros(n)

        for j, crit in enumerate(self.criteria):
            if self.beneficial[crit]:
                v_plus[j] = np.max(V[:, j])
                v_minus[j] = np.min(V[:, j])
            else:
                v_plus[j] = np.min(V[:, j])
                v_minus[j] = np.max(V[:, j])

        # 5. Calcul des distances euclidiennes S+ et S-
        S_plus = np.sqrt(np.sum((V - v_plus)**2, axis=1))
        S_minus = np.sqrt(np.sum((V - v_minus)**2, axis=1))

        # 6. Indice de proximité relative C_i
        denom = S_plus + S_minus
        denom[denom == 0] = 1e-9
        C = S_minus / denom

        # Injection des résultats
        df_res["ideal_distance_pos"] = np.round(S_plus, 4)
        df_res["ideal_distance_neg"] = np.round(S_minus, 4)
        df_res["topsis_score"] = np.round(C, 4)
        df_res["topsis_rank"] = df_res["topsis_score"].rank(ascending=False, method="min").astype(int)

        return df_res.sort_values(by="topsis_rank")


def evaluate_candidate_zones(communes_df: pd.DataFrame, custom_weights: Dict[str, float] = None) -> pd.DataFrame:
    """
    Prépare les critères d'opportunité d'implantation pour chaque commune et calcule le score TOPSIS.
    
    Critères d'opportunité :
    - besoin_puissance : inverse de la puissance existante (les zones sous-équipées sont prioritaires)
    - besoin_points_charge : inverse du nombre de points de charge existants
    - deficit_recharge_rapide : proportion de recharge non rapide
    - deficit_24_7 : proportion de bornes non ouvertes 24/7
    """
    df = communes_df.copy()

    # Création des indicateurs de besoin/opportunité (plus la valeur est élevée, plus le besoin est fort)
    max_pdc = df["total_pdc"].max() + 1
    max_p = df["puissance_totale_kw"].max() + 1

    df["besoin_points_charge"] = max_pdc - df["total_pdc"]
    df["besoin_puissance"] = max_p - df["puissance_totale_kw"]
    df["deficit_recharge_rapide"] = 1.0 - df["part_rapide"]
    df["deficit_24_7"] = 1.0 - df["part_24_7"]

    # Pondérations par défaut (orientées transition énergétique et maillage territorial)
    weights = custom_weights or {
        "besoin_points_charge": 0.30,
        "besoin_puissance": 0.35,
        "deficit_recharge_rapide": 0.20,
        "deficit_24_7": 0.15,
    }

    beneficial = {
        "besoin_points_charge": True,
        "besoin_puissance": True,
        "deficit_recharge_rapide": True,
        "deficit_24_7": True,
    }

    model = TopsisModel(criteria_weights=weights, criteria_beneficial=beneficial)
    ranked_df = model.fit_transform(df)
    return ranked_df
