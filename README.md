# Biathlon : stratégie de la semaine finale, Joonas Seppälä (coureur C, ATH883)

Objectif du coureur : se qualifier pour la Mass Start du dernier jour. Le top 25 du général est hors de portée ; il doit donc finir parmi les 5 meilleurs aux points de l'étape (Individuelle + Sprint + Poursuite) parmi les athlètes hors top 25.

Énoncé : [enonce/ENONCE.md](enonce/ENONCE.md). Dictionnaire des données : [enonce/DICTIONNAIRE.md](enonce/DICTIONNAIRE.md).

## Résultats en bref

| Résultat | Valeur | Source |
|---|---|---|
| Points d'étape nécessaires | environ 53 pour une chance sur deux, 60 pour 80 % | 06 |
| Points marqués avec ses rangs habituels | environ 40 | 06 |
| Probabilité de qualification sans stratégie | 32 % (intervalle à 80 % : 19 % à 47 %) | 06, 07 |
| Probabilité avec la stratégie (respiration, FC -2 points à l'arrivée au tir) | 40 % (25 % à 56 %) | 07 |
| Gain de la stratégie | environ +7 points (+6 à +9), si la baisse de FC est obtenue | 07 |
| Calibration du simulateur dans sa zone | 28 % prédit contre 13 % observé : probabilités à lire comme une borne haute | 06 |
| Pendant la course | il remonte : +7 places entre le 1er tir et l'arrivée en Sprint (peloton : 0), +3 à 4 au dernier tir debout | 03 |
| Repère au tir | 155 à 160 bpm en entrant au pas de tir (FC max 190) | 07 |

Stratégie retenue : la qualification se joue au tir, pas à ski. Il ne faut pas ralentir avant le tir, car cela coûte plus en ski que ce que cela fait gagner au tir. La FC se contrôle par la respiration dans la descente vers le stade. L'Individuelle et le Sprint sont les courses clés, et des plans B donnent le rang à viser après chaque course.

## Démarche

Les relations sont mesurées sur le peloton, où les données suffisent. On vérifie ensuite que Seppälä ne s'en écarte pas, puis on les combine dans un simulateur pour tester des stratégies qui portent sur ses points forts. Seppälä est toujours comparé à trois groupes : le peloton, l'élite (top 10) et ses proches au général (10 athlètes).

| Étape | Méthode |
|---|---|
| Profil | Temps de course décomposé en ski + pas de tir + pénalités ; ski en % d'écart au médian de la course |
| Modèle de tir | Régression logistique (statsmodels) : FC à l'arrivée par position, vent, niveau propre à chaque athlète |
| Modèle de ski | Régressions linéaires : effet de la vitesse d'approche sur la FC à l'arrivée, fatigue tour après tour |
| Simulateur | Monte-Carlo du week-end (forme du jour à ski, fautes binomiales, Poursuite partant des écarts du Sprint, règle de qualification), calibré sur les 9 étapes de la saison |
| Incertitude | 200 tirages des paramètres (coefficients du modèle de tir, niveaux de ski), toutes les stratégies jugées sur les mêmes week-ends simulés |

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) et Python 3.13.

```bash
uv sync          # crée .venv, installe les dépendances et le paquet biathlon (src/)
uv run pytest    # 14 tests : règle de qualification, cohérence des données, groupes, simulateur
```

Données : les CSV et final_week.json sont versionnés dans data/. Les séries temporelles (data/timeseries/*.parquet, 36 fichiers, environ 80 Mo) ne le sont pas : copier le dossier fourni dans data/timeseries/. Elles sont nécessaires aux notebooks et à une partie des tests. Le code ne les lit jamais en entier : une course et quelques colonnes à la fois.

## Exécution

Les notebooks s'exécutent dans l'ordre, sur le kernel du projet (.venv). Le 07 réutilise une figure du 05. Le 06 et le 07 prennent chacun quelques minutes (simulations, 200 tirages d'incertitude au 07). Les graines aléatoires sont fixées : deux exécutions donnent les mêmes chiffres.

```bash
uv run jupyter lab notebooks/
# ou sans interface :
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
```

| Notebook | Contenu |
|---|---|
| 01_audit | Qualité des données, contrôles de cohérence entre tables |
| 02_objective | Règle de qualification reconstruite sur la saison, seuil historique, référence simple |
| 03_strategie_macro | Profil du coureur (ski, tir, formats) comparé aux trois groupes, évolution de ses places pendant la course |
| 04_modele_tir | Modèle de tir : FC à l'arrivée, vent, position |
| 05_modele_ski | Modèle de ski : approche du pas de tir, profil de la finale, fatigue, FC pendant le ski |
| 06_simulateur | Simulateur : validation et calibration, probabilité de référence, leviers, retour sur ses courses |
| 07_strategie | Effet de la stratégie et son incertitude, objectifs course par course, plans B, repères pour le coureur (courses exemples, plage de FC), message au coureur |

Les figures sont écrites dans outputs/figures/. La présentation (25 slides, notes de l'orateur incluses) est [outputs/presentation_seppala.pptx](outputs/presentation_seppala.pptx).

## Organisation du code

Les notebooks racontent l'analyse ; la logique réutilisable vit dans src/biathlon/ et est testée.

```
src/biathlon/
  __init__.py         ATHLETE_ID (coureur étudié)
  load.py             chargement des données brutes
  audit.py            notebook 01 : contrôles de cohérence entre tables
  objective.py        notebook 02 : règle de qualification à la Mass Start
  strategie_macro.py  notebook 03 : temps de ski, pénalités, profil des athlètes
  modele_tir.py       notebook 04 : FC à l'arrivée, régression logistique
  modele_ski.py       notebook 05 : approche du pas de tir, temps par tour, FC pendant le ski
  simulateur.py       notebooks 06-07 : simulateur, calibration, leviers, plans B, incertitude des paramètres
  groups.py           groupes de comparaison : peloton, élite (top 10), proches (10)
  viz.py              style et palette des graphiques (une couleur réservée par groupe)
test/                 tests pytest
notebooks/            analyse narrative, 01 à 07
outputs/              figures et présentation (.pptx)
```

## Limites principales

- Les modèles sont observationnels : ils montrent qu'un même athlète tire moins bien quand il arrive plus haut en FC, sans exclure une cause commune.
- L'effet de la respiration sur la FC au pas de tir n'est pas mesuré : le gain de la stratégie suppose que la baisse de FC est obtenue.
- Le simulateur tire le ski et le tir indépendamment. Chez Seppälä ils sont liés, ce qui le rend plus régulier en réalité que dans le simulateur.
- La calibration est faite sur la saison qui a servi à estimer les paramètres : elle est optimiste.
- Les dates de la finale suivent final_week.json (18 au 22 mars 2027), qui diffère des jours cités dans l'énoncé.

## Usage des outils d'IA

La répartition du travail est la suivante.

- La trame et les choix sont de moi : les questions posées, le périmètre (une stratégie construite autour du tir, l'approche du pas de tir, la fatigue tour par tour), les comparaisons systématiques au peloton, à l'élite et aux proches, les analyses à mener ou à écarter, les leviers testés, la stratégie retenue, les plans B, les repères donnés au coureur et le contenu de la présentation.
- Le code est écrit par Claude (Claude Code), à partir de mes consignes : le paquet src/biathlon, les tests, les notebooks, les figures et la mise en forme de la présentation.
- Claude a aussi servi de relecteur : audit des notebooks, vérification des chiffres, explication des méthodes. Ses propositions ont été retenues ou écartées par moi, et chaque résultat a été relu et interprété par moi.
