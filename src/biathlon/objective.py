"""Notebook 02 — objectif : règle de qualification à la Mass Start, reconstruite sur les étapes passées.

Règle : 30 partants = les 25 premiers du général AVANT la course (donc après
l'Individuelle, le Sprint et la Poursuite de l'étape) + les 5 meilleurs
non-qualifiés aux points d'étape (somme des points de ces 3 courses).
"""

import pandas as pd

WEEKEND_FORMATS = ["individual", "sprint", "pursuit"]
N_TOP_GENERAL = 25  # qualifiés d'office par le classement général
N_EXTRA = 5  # places supplémentaires aux points d'étape

COLUMNS = [
    "stage",
    "athlete_id",
    "stage_points",
    "general_points",
    "general_rank",
    "is_top25",
    "eligible_rank",
    "qualified_ms",
]


def weekend_table(results: pd.DataFrame, races: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (étape, athlète) :
    - stage_points   : points des 3 premières courses de l'étape
    - general_points : points cumulés (étapes précédentes + ces 3 courses)
    - general_rank   : rang au général après ces 3 courses
    - is_top25       : qualifié d'office par le général
    - eligible_rank  : rang aux points d'étape parmi les non-top-25 (NaN sinon)
    - qualified_ms   : partira à la Mass Start

    Limite : en cas d'égalité de points, l'ordre est arbitraire (ordre
    d'athlete_id) car le règlement de départage n'est pas fourni.
    """
    data = results.merge(
        races[["race_id", "stage", "format"]], on="race_id", how="left"
    )
    data["points"] = data["points"].fillna(0)  # DNF : pas de points

    frames = []
    for stage in sorted(data["stage"].unique()):
        # Points des 3 courses du week-end (sans la Mass Start)
        weekend = data[(data["stage"] == stage) & data["format"].isin(WEEKEND_FORMATS)]
        stage_points = weekend.groupby("athlete_id")["points"].sum()

        # Points de toutes les courses des étapes précédentes (Mass Start incluse)
        previous = data[data["stage"] < stage].groupby("athlete_id")["points"].sum()

        t = pd.DataFrame(
            {
                "stage_points": stage_points,
                "general_points": previous.add(stage_points, fill_value=0),
            }
        ).fillna(0)

        # Classement général
        t = t.sort_values("general_points", ascending=False, kind="stable")
        t["general_rank"] = range(1, len(t) + 1)
        t["is_top25"] = t["general_rank"] <= N_TOP_GENERAL

        # Classement aux points d'étape, uniquement parmi les non-qualifiés
        eligible = t[~t["is_top25"]].sort_values(
            "stage_points", ascending=False, kind="stable"
        )
        t["eligible_rank"] = pd.Series(
            range(1, len(eligible) + 1), index=eligible.index
        )

        t["qualified_ms"] = t["is_top25"] | (t["eligible_rank"] <= N_EXTRA)
        t["stage"] = stage
        frames.append(t.reset_index())  # athlete_id redevient une colonne

    return pd.concat(frames, ignore_index=True)[COLUMNS]


def qualification_threshold(table: pd.DataFrame) -> pd.Series:
    """Points d'étape du 5e (dernier) qualifié via les points d'étape, par étape."""
    return table[table["eligible_rank"] == N_EXTRA].set_index("stage")["stage_points"]
