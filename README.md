# Biathlon : stratégie de la semaine finale, Joonas Seppälä (coureur C)

Objectif du coureur : **être qualifié pour la Mass Start du dimanche**, c'est-à-dire finir
parmi les 5 meilleurs aux points d'étape (Individuelle + Sprint + Poursuite) hors top 25 du général.
Énoncé : [enonce/ENONCE.md](enonce/ENONCE.md), dictionnaire : [enonce/DICTIONNAIRE.md](enonce/DICTIONNAIRE.md).

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) et Python 3.13.

```bash
uv sync                # crée .venv, installe les dépendances et le paquet `biathlon` (src/)
uv run pytest          # contrôles : règle de qualification, cohérence des données, groupes, simulateur
```

Données : les CSV et `final_week.json` sont versionnés dans `data/`. Les séries temporelles
(`data/timeseries/*.parquet`, ~80 Mo) ne le sont pas : copier le dossier fourni dans `data/timeseries/`.
Ils sont nécessaires aux notebooks et à une partie des tests.

## Exécution

Les notebooks s'exécutent dans l'ordre (le 07 réutilise une figure du 05), sur le kernel du projet (`.venv`).
Le 06 et le 07 prennent chacun quelques minutes (simulations, 200 tirages d'incertitude au 07) :

```bash
uv run jupyter lab notebooks/
# ou sans interface :
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
```

| Notebook | Contenu |
|---|---|
| `01_audit` | Qualité des données, contrôles de cohérence entre tables |
| `02_objective` | Règle de qualification à la Mass Start, seuil historique, probabilité de référence |
| `03_strategie_macro` | Profil du coureur (ski, tir, formats) et stratégie globale de la semaine |
| `04_modele_tir` | Modèle de tir (M1) : FC à l'arrivée, vent, position |
| `05_modele_ski` | Modèle de ski (M2) : approche du pas de tir, profil de la finale, fatigue au fil des tours |
| `06_simulateur` | Simulateur Monte-Carlo de la semaine finale : validation, probabilité de qualification, leviers, retour sur ses courses |
| `07_strategie` | Conclusion : effet de la stratégie et son incertitude, fiche course par course, plans B, message au coureur |

Les figures sont écrites dans `outputs/figures/` ; la sélection pour la présentation est dans
[outputs/presentation_figures.md](outputs/presentation_figures.md).

## Organisation du code

```
src/biathlon/
  __init__.py        ATHLETE_ID (coureur étudié)
  load.py            chargement des données brutes
  audit.py           notebook 01 : contrôles de cohérence entre tables
  objective.py       notebook 02 : règle de qualification à la Mass Start reconstruite sur la saison
  strategie_macro.py notebook 03 : temps de ski, pénalités, profil de l’athlète
  modele_tir.py      notebook 04 : modèle de tir (FC à l’arrivée, régression logistique)
  modele_ski.py      notebook 05 : approche du pas de tir, temps de ski par tour, FC pendant le ski
  simulateur.py      notebooks 06-07 : simulateur, validation et calibration, leviers, incertitude des paramètres
  groups.py          groupes de comparaison : peloton, élite (top 10), proches (10)
  viz.py             style et palette des graphiques
test/                tests pytest
notebooks/           analyse narrative (la logique réutilisable vit dans src/)
```

## Usage des outils d'IA

Claude (Claude Code) a servi d'assistant : audit du code et des notebooks, propositions
de structure et de modélisation, écriture d'une partie du code. Les choix d'analyse et
leur interprétation ont été relus et validés par moi.
