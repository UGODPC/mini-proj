"""Module d'Optimisation Combinatoire : Programmation Linéaire en Nombres Entiers (PLNE).

Résout le problème du Sac à dos multi-contraintes (Knapsack Problem) pour sélectionner
la combinaison exacte d'implantations de bornes qui maximise le gain d'utilité collective
(scores TOPSIS) sous une contrainte d'enveloppe budgétaire stricte et d'équité territoriale.

Solveur : SciPy MILP (moteur HiGHS - Simplex & Branch-and-Bound de pointe).
100% Mathématique et Algorithmique (Hors Machine Learning).
"""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds


class BudgetOptimizer:
    """Solveur d'optimisation mathématique sous contrainte budgétaire."""

    def __init__(self, budget: float, default_cost_per_station: float = 18000.0):
        """
        Args:
            budget: Enveloppe financière totale allouée (en €).
            default_cost_per_station: Coût de base estimé pour l'implantation d'une station (en €).
        """
        self.budget = float(budget)
        self.default_cost_per_station = float(default_cost_per_station)

    def optimize(
        self,
        candidate_df: pd.DataFrame,
        cost_column: str = None,
        max_stations_per_dept: int = None
    ) -> Tuple[pd.DataFrame, Dict]:
        """
        Résout le problème d'optimisation linéaire en nombres entiers (PLNE) :
        
            Maximiser    sum(c_i * x_i)  [Utilité collective totale / scores TOPSIS]
            Sous         sum(cout_i * x_i) <= Budget
            Et           sum(x_i dans dept_k) <= max_stations (équité territoriale)
            Avec         x_i in {0, 1}
        
        Args:
            candidate_df: DataFrame des communes candidates évaluées par TOPSIS
            cost_column: Colonne du coût estimé (si None, modulé automatiquement)
            max_stations_per_dept: Plafond de bornes par département
        """
        df = candidate_df.copy().reset_index(drop=True)
        n = len(df)

        if n == 0:
            return df, {"statut_solveur": "EMPTY", "budget_consomme": 0}

        # 1. Estimation du coût de projet par zone candidate
        if cost_column and cost_column in df.columns:
            costs = df[cost_column].to_numpy(dtype=float)
        else:
            base = self.default_cost_per_station
            # Surcoût réaliste si la zone nécessite un renforcement électrique lourd
            max_besoin = df["besoin_puissance"].max() if "besoin_puissance" in df.columns else 1.0
            surcout = (df["besoin_puissance"] / (max_besoin + 1e-9) * 12000.0).to_numpy() if "besoin_puissance" in df.columns else np.zeros(n)
            costs = base + surcout
            df["cout_estime_euros"] = costs.round(0)

        scores = df["topsis_score"].to_numpy(dtype=float)

        # 2. Vecteur objectif : SciPy minimise, donc on minimise -scores pour maximiser
        c = -scores

        # 3. Matrice des contraintes linéaires A @ x <= b
        row_constraints = [costs]
        lhs_lower = [0.0]
        lhs_upper = [self.budget]

        # Contrainte d'équité territoriale (optionnelle)
        if max_stations_per_dept and "departement" in df.columns:
            for dept, group_indices in df.groupby("departement").groups.items():
                dept_row = np.zeros(n)
                dept_row[list(group_indices)] = 1.0
                row_constraints.append(dept_row)
                lhs_lower.append(0.0)
                lhs_upper.append(float(max_stations_per_dept))

        A = np.vstack(row_constraints)
        constraints = LinearConstraint(A, lhs_lower, lhs_upper)

        # 4. Contraintes de variables : x_i in {0, 1} (binaires)
        integrality = np.ones(n)  # 1 = integer constraint
        bounds = Bounds(0, 1)

        # 5. Résolution via le solveur HiGHS (Branch and Bound exact)
        res = milp(c=c, constraints=constraints, integrality=integrality, bounds=bounds)

        if res.success:
            decisions = (res.x > 0.5).astype(bool)
            status_str = "Optimal (HiGHS Solver)"
        else:
            # Fallback glouton (Greedy knapsack) si budget minuscule ou infaisabilité
            decisions = np.zeros(n, dtype=bool)
            running_cost = 0.0
            # Trier par ratio efficacité score / coût
            ratio_idx = np.argsort(-(scores / (costs + 1e-9)))
            for idx in ratio_idx:
                if running_cost + costs[idx] <= self.budget:
                    decisions[idx] = True
                    running_cost += costs[idx]
            status_str = f"Glouton heuristique ({res.status_message})"

        df["retenu_pour_implantation"] = decisions
        selected_df = df[df["retenu_pour_implantation"]].sort_values(by="topsis_score", ascending=False).copy()

        total_spent = float(np.sum(costs[decisions]))
        total_utility = float(np.sum(scores[decisions]))

        stats = {
            "statut_solveur": status_str,
            "budget_initial": self.budget,
            "budget_consomme": round(total_spent, 2),
            "reliquat_budget": round(self.budget - total_spent, 2),
            "nb_stations_selectionnees": int(len(selected_df)),
            "utilite_totale_obtenue": round(total_utility, 4),
            "efficacite_budgetaire": round(total_utility / (total_spent + 1e-9) * 100000, 2)
        }

        return selected_df, stats
