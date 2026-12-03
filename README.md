# Biathlon : stratégie de la semaine finale, Joonas Seppälä (coureur C)

Objectif du coureur : **être qualifié pour la Mass Start du dimanche**, c'est-à-dire finir
parmi les 5 meilleurs aux points d'étape (Individuelle + Sprint + Poursuite) hors top 25 du général.
Énoncé : [enonce/ENONCE.md](enonce/ENONCE.md), dictionnaire : [enonce/DICTIONNAIRE.md](enonce/DICTIONNAIRE.md).

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) et Python 3.13.

```bash
uv sync                # crée .venv, installe les dépendances et le paquet `biathlon` (src/)
uv run pytest          # contrôles : règle de qualification, cohérence des données, groupes
```

Données : les CSV et `final_week.json` sont versionnés dans `data/`. Les séries temporelles
(`data/timeseries/*.parquet`, ~80 Mo) ne le sont pas : copier le dossier fourni dans `data/timeseries/`.

## Exécution

Les notebooks s'exécutent dans l'ordre, sur le kernel du projet (`.venv`) :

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

Les figures de la présentation sont écrites dans `outputs/figures/`.

## Organisation du code

```
src/biathlon/
  __init__.py        ATHLETE_ID (coureur étudié)
  load.py            chargement des données brutes
  checks.py          contrôles de cohérence entre tables
  qualification.py   règle de qualification à la Mass Start reconstruite sur la saison
  groups.py          groupes de comparaison (elite, peers, rivals)
  viz.py             style et palette des graphiques
test/                tests pytest
notebooks/           analyse narrative (la logique réutilisable vit dans src/)
```

## Usage des outils d'IA

Claude (Claude Code) a servi d'assistant : audit du code et des notebooks, propositions
de structure et de modélisation, écriture d'une partie du code. Les choix d'analyse et
leur interprétation ont été relus et validés par moi.
