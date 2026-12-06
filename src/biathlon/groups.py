"""Groupes de comparaison, définis à partir du classement AVANT la finale."""

import pandas as pd

from biathlon import ATHLETE_ID
from biathlon.objective import N_TOP_GENERAL


def build_groups(standings: pd.DataFrame, athlete_id: str = ATHLETE_ID,
                 n_elite: int = 10, n_peers: int = 10) -> dict[str, list[str]]:
    """Retourne des listes d'athlete_id (l'athlète étudié n'est dans aucune).

    - elite  : les n premiers du général, la référence « ce qui gagne »
    - peers  : les n plus proches de lui au général, son niveau actuel
    - rivals : tous ceux au-delà du top 25, les adversaires réels pour les
               5 places de Mass Start attribuées aux points d'étape
    """
    s = standings.sort_values("rank")
    my_rank = int(s.loc[s["athlete_id"] == athlete_id, "rank"].iloc[0])
    others = s[s["athlete_id"] != athlete_id]

    return {
        "elite": others.head(n_elite)["athlete_id"].tolist(),
        "peers": others.assign(d=(others["rank"] - my_rank).abs())
                       .nsmallest(n_peers, "d")["athlete_id"].tolist(),
        "rivals": others.loc[others["rank"] > N_TOP_GENERAL, "athlete_id"].tolist(),
    }


def comparison_groups(standings: pd.DataFrame, athlete_id: str = ATHLETE_ID) -> dict[str, list[str]]:
    """Les 4 séries des comparaisons simples, dans l'ordre d'affichage :
    peloton (tous sauf lui), élite, proches au classement, et l'athlète lui-même."""
    g = build_groups(standings, athlete_id)
    others = standings.loc[standings["athlete_id"] != athlete_id, "athlete_id"].tolist()
    return {"Peloton": others, "Élite (top 10)": g["elite"],
            "Proches (10)": g["peers"], "Seppälä": [athlete_id]}
