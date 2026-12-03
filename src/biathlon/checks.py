"""Contrôles de cohérence entre les tables.

Chaque fonction renvoie les lignes en anomalie (DataFrame vide = contrôle OK).
On les appelle dans le notebook d'audit et dans les tests.
"""

import pandas as pd

BOUTS = [f"misses_bout{i}" for i in range(1, 5)]
TIME_TOL_S = 0.05  # tolérance : égalités à l'arrivée et arrondis flottants


def _finishers(results: pd.DataFrame) -> pd.DataFrame:
    return results[results["status"] == "FIN"]


def misses_sum_mismatch(results: pd.DataFrame) -> pd.DataFrame:
    """Somme des fautes par passage différente du total."""
    fin = _finishers(results)
    return fin[fin[BOUTS].sum(axis=1) != fin["misses_total"]]


def points_mismatch(results: pd.DataFrame, points_by_rank: list[int]) -> pd.DataFrame:
    """Points attribués différents du barème appliqué au rang."""
    fin = _finishers(results)
    expected = fin["rank"].map(
        lambda r: points_by_rank[int(r) - 1] if r <= len(points_by_rank) else 0
    )
    return fin[expected != fin["points"]]


def shots_vs_results_mismatch(results: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """Nombre de balles manquées (shots.csv) différent de misses_total (results.csv)."""
    missed = (
        shots.assign(miss=1 - shots["hit"])
        .groupby(["race_id", "athlete_id"])["miss"].sum()
    )
    fin = _finishers(results).set_index(["race_id", "athlete_id"])
    joined = fin.join(missed, how="left")
    return joined[joined["miss"] != joined["misses_total"]].reset_index()


def rank_time_mismatch(results: pd.DataFrame, races: pd.DataFrame) -> pd.DataFrame:
    """Courses où l'ordre des rangs contredit l'ordre d'arrivée.

    Arrivée = time_s, sauf en Poursuite où le classement se fait sur
    start_offset_s + time_s (le départ est décalé du retard au Sprint).
    """
    fin = _finishers(results).merge(races[["race_id", "format"]], on="race_id")
    fin = fin.assign(
        arrival=fin["time_s"]
        + fin["start_offset_s"].where(fin["format"] == "pursuit", 0)
    ).sort_values(["race_id", "rank"])
    step = fin.groupby("race_id")["arrival"].diff()
    return fin[step < -TIME_TOL_S]


def starters_per_race(results: pd.DataFrame, races: pd.DataFrame) -> pd.DataFrame:
    """Nombre de lignes par course : révèle les non-partants absents du fichier."""
    return (
        results.merge(races[["race_id", "format"]], on="race_id")
        .groupby(["race_id", "format"]).size().rename("n").reset_index()
    )
