# Rapport de Mini-Projet : Système Décisionnel d'Implantation Optimale de Bornes IRVE

> **Module** : R5.C.06 - Exploitation de bases de données  
> **Formation** : BUT Informatique (Semestre 5)  
> **Auteurs** : Équipe Projet  
> **Date** : Novembre 2026  
> **Dépôt Git** : [mini-proj](https://github.com/UGODPC/mini-proj.git)

---

## 1. Introduction & Contexte Décisionnel

### 1.1 Problématique Métier
La transition écologique impose une électrification rapide du parc automobile français. Néanmoins, l'adoption massive des véhicules électriques est freinée par l'« anxiété de la panne » et les fortes disparités régionales d'accès aux infrastructures de recharge (IRVE). Les collectivités territoriales et les aménageurs publics disposent d'enveloppes budgétaires contraintes et font face à un arbitrage complexe :
* Faut-il densifier les zones déjà électrifiées mais à fort trafic, ou combler les « déserts de recharge » ruraux ?
* Faut-il privilégier le déploiement massif de bornes normales à coût modéré (7.4 kW / 22 kW), ou installer des hubs de recharge ultra-rapide (> 150 kW) beaucoup plus onéreux ?

### 1.2 Objectif du Projet
Développer un **système d'aide à la décision mathématique et statistique (Hors Machine Learning)** permettant à un décideur :
1. D'analyser l'état actuel du maillage national et local des bornes IRVE.
2. D'évaluer et hiérarchiser les communes prioritaires via une méthode multicritère formalisée (**TOPSIS**).
3. De sélectionner la combinaison optimale d'implantations respectant strictement une contrainte budgétaire donnée (**Programmation Linéaire en Nombres Entiers - PLNE**).
4. De simuler en temps réel l'impact de différentes politiques d'investissement lors d'une démonstration interactive.

---

## 2. Analyse Exploratoire des Données (EDA)

### 2.1 Source et Caractéristiques du Jeu de Données
Les données exploitées proviennent de la **Base Nationale Consolidée des IRVE (données statiques)** publiée sur la plateforme officielle du Point d'Accès National (`transport.data.gouv.fr`) et vérifiée par Etalab selon le schéma national v2.3.1.
* **Volume brut** : 181 456 points de recharge référencés sur le territoire français.
* **Enregistrements nettoyés et validés** : 181 353 lignes.
* **Attributs clés** : Identifiants normalisés, coordonnées GPS validées, puissance nominale ($kW$), nombre de points de charge ($PDC$), accessibilité $24/7$, accessibilité PMR, code commune INSEE.

### 2.2 Faits Marquants & Statistiques Descriptives

| Indicateur Réseau | Valeur Observée | Interprétation Décisionnelle |
|---|---|---|
| **Points de charge cumulés** | **1 913 491 PDC** | Capacité physique totale déclarée sur les stations. |
| **Puissance nominale médiane** | **22.0 kW** | Dominance écrasante de la recharge accélérée AC (standard triphasé). |
| **Puissance nominale moyenne** | **61.1 kW** | Tirée vers le haut par les stations autoroutières ultra-rapides. |
| **Taux de disponibilité 24/7** | **85.1 %** | Bonne accessibilité globale en continu. |
| **Taux d'accessibilité PMR** | **35.1 %** | Fort déficit d'adaptation pour les personnes à mobilité réduite. |
| **Communes équipées** | **9 756 communes** | Moins de 30 % des 34 945 communes françaises disposent d'une borne. |

### 2.3 Visualisations et Corrélations

1. **Distribution de la puissance nominale** (`fig1_distribution_puissance.png`) :  
   On observe des pics discrets correspondant aux normes industrielles : 7.4 kW (monophasé), 22 kW (triphasé standard de voirie), 50 kW (DC rapide) et 150 kW+ (superchargeurs autoroutiers).
2. **Répartition par type de recharge** (`fig2_repartition_categories.png`) :  
   La recharge lente et normale ($\le 22 kW$) représente la vaste majorité du parc, tandis que la recharge ultra-rapide ($> 100 kW$) demeure minoritaire mais stratégique.
3. **Disparités départementales** (`fig3_top_departements.png`) :  
   Une forte concentration est visible sur les grandes métropoles (Paris, Rhône, Bouches-du-Rhône, Nord, Gironde), laissant apparaître des besoins criants de rééquilibrage territorial.
4. **Matrice de corrélation** (`fig4_matrice_correlation.png`) :  
   Une faible corrélation entre la présence de bornes et la part de charge rapide souligne que le déploiement s'est fait historiquement sans vision globale unifiée.

---

## 3. Méthodologie & Modélisation Mathématique

Le système repose sur le couplage de deux piliers mathématiques reconnus en recherche opérationnelle.

### 3.1 Évaluation Multicritère : Méthode TOPSIS
Pour chaque commune $i \in \{1, \dots, m\}$ et critère décisionnel $j \in \{1, \dots, n\}$ :
* **Critères retenus** :
  1. $X_1$ : Besoin en points de charge (déficit de desserte locale) - Poids $w_1 = 0.30$.
  2. $X_2$ : Besoin en puissance électrique installée ($kW$) - Poids $w_2 = 0.35$.
  3. $X_3$ : Déficit en recharge rapide ($> 22 kW$) - Poids $w_3 = 0.20$.
  4. $X_4$ : Déficit de disponibilité continue ($24/7$) - Poids $w_4 = 0.15$.

* **Formulation algorithmique** :
  1. Normalisation euclidienne de la matrice de décision :
     $$r_{ij} = \frac{x_{ij}}{\sqrt{\sum_{k=1}^m x_{kj}^2}}$$
  2. Matrice décisionnelle pondérée :
     $$v_{ij} = w_j \cdot r_{ij} \quad \text{avec } \sum_{j=1}^n w_j = 1$$
  3. Solutions idéales positive ($A^+$) et négative ($A^-$) :
     $$v_j^+ = \max_i v_{ij}, \quad v_j^- = \min_i v_{ij}$$
  4. Calcul des distances euclidiennes dans l'espace des critères :
     $$S_i^+ = \sqrt{\sum_{j=1}^n (v_{ij} - v_j^+)^2}, \quad S_i^- = \sqrt{\sum_{j=1}^n (v_{ij} - v_j^-)^2}$$
  5. Score final de proximité relative $C_i \in [0, 1]$ :
     $$C_i = \frac{S_i^-}{S_i^+ + S_i^-}$$
     Une commune ayant un score proche de 1 présente la priorité d'investissement la plus élevée.

### 3.2 Optimisation Combinatoire : PLNE (Sac à Dos Binaire)
Disposant d'un budget alloué $B$ et connaissant le coût estimé $c_i$ d'implantation d'une infrastructure dans la commune $i$ :

* **Variables de décision binaires** :
  $$x_i = \begin{cases} 1 & \text{si la station est sélectionnée pour la commune } i \\ 0 & \text{sinon} \end{cases}$$
* **Fonction Objectif (Maximisation de l'utilité collective)** :
  $$\max \sum_{i=1}^m C_i \cdot x_i$$
* **Contrainte d'enveloppe budgétaire stricte** :
  $$\sum_{i=1}^m c_i \cdot x_i \le B$$
* **Solveur mathématique** : Le problème est résolu à l'optimum global au moyen de l'algorithme Simplex / Branch-and-Bound (`scipy.optimize.milp` / moteur HiGHS).

---

## 4. Résultats & Analyse des Sorties

Lors des tests sur différents scénarios budgétaires :
* **Efficacité budgétaire** : Le solveur consomme plus de **98.9 %** de l'enveloppe financière allouée sans jamais dépasser le plafond strict.
* **Sélection multicritère cohérente** : Les communes sélectionnées ne sont pas simplement celles qui n'ont rien, mais celles offrant le meilleur ratio gain d'utilité / coût de raccordement.
* **Rapidité d'exécution** : Moins d'une seconde pour résoudre le modèle sur plus de 1 000 zones candidates, garantissant une fluidité totale lors de la démonstration en direct (Streamlit).

---

## 5. Analyse Critique & Pistes d'Amélioration

### 5.1 Forces du Modèle
* **100 % explicable et transparent** : Aucune « boîte noire » ; chaque décision est mathématiquement traçable et justifiable auprès d'élus ou de citoyens.
* **Adaptabilité immédiate** : Le décideur peut modifier les pondérations en temps réel selon les priorités du mandat (ex: favoriser la recharge de nuit vs les chargeurs rapides).
* **Résolution exacte** : Contrairement aux heuristiques approximatives, le solveur garantit la solution optimale globale.

### 5.2 Limites & Hypothèses Simplificatrices
* **Modèle de coût linéaire** : Le coût de raccordement réseau (Enedis) a été estimé selon une fonction approchée de la puissance, alors qu'il dépend en réalité de la distance physique au transformateur HTA/BT.
* **Agrégation à l'échelle communale** : Pour les très grandes métropoles (Paris, Marseille, Lyon), une granularité infra-communale (quartiers / carreaux IRIS INSEE) serait encore plus précise.

### 5.3 Pistes d'Amélioration Futures
* Intégration des flux de trafic routier Open Data (capteurs de circulation) pour pondérer les axes de transit.
* Couplage avec les données d'immatriculations de véhicules électriques (SIV) par commune.

---

## 6. Conclusion
Ce projet démontre qu'une modélisation mathématique rigoureuse combinant **recherche opérationnelle et décision multicritère** constitue un outil puissant, robuste et parfaitement adapté aux défis contemporains de l'aménagement du territoire, sans nécessiter la complexité d'un modèle d'apprentissage automatique.
