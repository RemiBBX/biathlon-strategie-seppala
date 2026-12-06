"""Notebook 01 — audit : contrôles de cohérence entre les tables.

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


def duplicate_seconds(race_ids) -> pd.DataFrame:
    """Secondes en double dans les séries temporelles : même (athlète, t_s) sur plusieurs lignes.
    Une ligne par course : nombre de lignes en double et part du total."""
    from biathlon import load

    rows = []
    for race_id in race_ids:
        ts = load.load_timeseries(race_id, columns=["athlete_id", "t_s"])
        n_dup = ts.duplicated(["athlete_id", "t_s"]).sum()
        rows.append({"race_id": race_id, "lignes_en_double": n_dup, "part_pct": n_dup / len(ts) * 100})
    return pd.DataFrame(rows)


def profile_shape_similarity(course_profiles: pd.DataFrame, n_points: int = 101) -> pd.DataFrame:
    """Corrélation entre le profil de l'Individuelle et celui des autres formats d'un même site,
    après mise à la même échelle de longueur (0 = départ de la boucle, 1 = fin)."""
    import numpy as np

    grid = np.linspace(0, 1, n_points)

    def shape(g):
        g = g.sort_values("s_m")
        return np.interp(grid, g["s_m"] / g["s_m"].max(), g["altitude_m"])

    rows = []
    for site, g in course_profiles.groupby("site"):
        ref = shape(g[g["format"] == "individual"])
        for fmt, gf in g[g["format"] != "individual"].groupby("format"):
            rows.append({"site": site, "format": fmt, "correlation": np.corrcoef(ref, shape(gf))[0, 1]})
    return pd.DataFrame(rows)
