"""Notebook 05 — modèle de ski (M2) : approche du pas de tir et fatigue au fil des tours."""

import pandas as pd

from biathlon import load


def approach_metrics(shots: pd.DataFrame, approach_s: float = 60.0, hr_window_s: float = 5.0) -> pd.DataFrame:
    """Mesures de l'approche du pas de tir, une ligne par (course, athlète, passage).

    - speed_ms : vitesse GPS moyenne sur les `approach_s` secondes de ski avant l'arrivée
    - speed_rel_pct : écart de cette vitesse à la médiane du peloton, même course et même passage
    - hr_entry_bpm : FC moyenne sur les `hr_window_s` secondes qui précèdent le début de l'approche
    """
    arrivals = shots.drop_duplicates(["race_id", "athlete_id", "bout"])[
        ["race_id", "athlete_id", "bout", "range_arrival_race_s"]]
    frames = []
    for race_id, arr in arrivals.groupby("race_id"):
        ts = load.load_timeseries(race_id, columns=["athlete_id", "t_s", "sector", "gps_speed_ms", "hr_bpm"])
        m = arr.merge(ts, on="athlete_id")
        # Secondes avant l'arrivée : 0 = arrivée, approach_s = début de l'approche
        before = m["range_arrival_race_s"] - m["t_s"]

        approach = m[before.between(0, approach_s, inclusive="right") & (m["sector"] == "ski")]
        speed = approach.groupby(["race_id", "athlete_id", "bout"])["gps_speed_ms"].mean()

        entry = m[before.between(approach_s, approach_s + hr_window_s)]
        hr_entry = entry.groupby(["race_id", "athlete_id", "bout"])["hr_bpm"].mean()

        frames.append(pd.DataFrame({"speed_ms": speed, "hr_entry_bpm": hr_entry}))
    out = pd.concat(frames).reset_index()

    # Vitesse relative au peloton sur la même approche (même course, même passage)
    median = out.groupby(["race_id", "bout"])["speed_ms"].transform("median")
    out["speed_rel_pct"] = (out["speed_ms"] / median - 1) * 100
    return out


def approach_segments(shots: pd.DataFrame, edges=(0, 30, 60, 120), hr_window_s: float = 5.0) -> pd.DataFrame:
    """Vitesse d'approche découpée en portions, une ligne par (course, athlète, passage).

    - v_0_30, v_30_60, ... : vitesse sur chaque portion (secondes avant l'arrivée),
      en écart (%) à la médiane du peloton sur la même portion du même passage
    - hr_entry_bpm : FC moyenne sur les `hr_window_s` secondes avant le début de la portion la plus ancienne
    """
    arrivals = shots.drop_duplicates(["race_id", "athlete_id", "bout"])[
        ["race_id", "athlete_id", "bout", "range_arrival_race_s"]]
    keys = ["race_id", "athlete_id", "bout"]
    frames = []
    for race_id, arr in arrivals.groupby("race_id"):
        ts = load.load_timeseries(race_id, columns=["athlete_id", "t_s", "sector", "gps_speed_ms", "hr_bpm"])
        m = arr.merge(ts, on="athlete_id")
        before = m["range_arrival_race_s"] - m["t_s"]
        cols = {}
        for lo, hi in zip(edges[:-1], edges[1:]):
            portion = m[before.between(lo, hi, inclusive="right") & (m["sector"] == "ski")]
            cols[f"v_{lo}_{hi}"] = portion.groupby(keys)["gps_speed_ms"].mean()
        entry = m[before.between(edges[-1], edges[-1] + hr_window_s)]
        cols["hr_entry_bpm"] = entry.groupby(keys)["hr_bpm"].mean()
        frames.append(pd.DataFrame(cols))
    out = pd.concat(frames).reset_index()

    # Chaque portion en écart à la médiane du peloton, même course et même passage
    for lo, hi in zip(edges[:-1], edges[1:]):
        col = f"v_{lo}_{hi}"
        out[col] = (out[col] / out.groupby(["race_id", "bout"])[col].transform("median") - 1) * 100
    return out


def lap_ski_times(race_ids) -> pd.DataFrame:
    """Temps de ski de chaque tour, une ligne par (course, athlète, tour).

    Un tour se termine à chaque entrée dans la zone de tir (le dernier à l'arrivée) ;
    on ne compte que les secondes en secteur ski, donc ni le tir ni la pénalité.
    """
    frames = []
    for race_id in race_ids:
        ts = load.load_timeseries(race_id, columns=["race_id", "athlete_id", "t_s", "sector"]).sort_values(["athlete_id", "t_s"])
        is_range = ts["sector"] == "range"
        # Entrée dans la zone de tir : seconde en range alors que la précédente ne l'était pas
        entry = is_range & ~is_range.groupby(ts["athlete_id"]).shift(fill_value=False)
        ts["lap"] = entry.groupby(ts["athlete_id"]).cumsum() + 1
        laps = ts[ts["sector"] == "ski"].groupby(["race_id", "athlete_id", "lap"]).size().rename("ski_s")
        frames.append(laps)
    out = pd.concat(frames).reset_index()
    out["n_laps"] = out.groupby(["race_id", "athlete_id"])["lap"].transform("max")
    return out


def ski_hr_pct(races: pd.DataFrame, athletes: pd.DataFrame,
               formats=("individual", "sprint", "pursuit")) -> pd.DataFrame:
    """FC médiane pendant le ski (% de la FC max de test), une ligne par (course, athlète).

    Seules les secondes en secteur ski comptent : ni le pas de tir ni la pénalité.
    """
    hr_max = athletes.set_index("athlete_id")["hr_max_test_bpm"]
    frames = []
    for race_id, fmt in races.loc[races["format"].isin(formats), ["race_id", "format"]].itertuples(index=False):
        ts = load.load_timeseries(race_id, columns=["athlete_id", "hr_bpm", "sector"])
        ts = ts[ts["sector"] == "ski"].dropna(subset=["hr_bpm"])
        pct = ts["hr_bpm"] / ts["athlete_id"].map(hr_max) * 100
        out = pct.groupby(ts["athlete_id"]).median().rename("hr_ski_pct").reset_index()
        out["race_id"], out["format"] = race_id, fmt
        frames.append(out)
    return pd.concat(frames, ignore_index=True)
