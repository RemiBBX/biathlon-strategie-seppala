"""Notebook 04 — modèle de tir (M1) : variables du tir et régression logistique."""

import pandas as pd

from biathlon import load


def hr_at_arrival(shots: pd.DataFrame, window_s: float = 5.0) -> pd.Series:
    """FC moyenne (bpm) sur les `window_s` secondes avant l'arrivée au pas de tir,
    par (course, athlète, passage).

    Le chrono t_s des séries temporelles est le même que range_arrival_race_s
    de shots.csv : on relie les deux tables directement.
    """
    arrivals = shots.drop_duplicates(["race_id", "athlete_id", "bout"])[
        ["race_id", "athlete_id", "bout", "range_arrival_race_s"]]
    frames = []
    for race_id, arr in arrivals.groupby("race_id"):
        ts = load.load_timeseries(race_id, columns=["athlete_id", "t_s", "hr_bpm"])
        # Chaque passage reçoit toutes les secondes de son athlète, puis on garde la fenêtre
        m = arr.merge(ts, on="athlete_id")
        in_window = m["t_s"].between(m["range_arrival_race_s"] - window_s, m["range_arrival_race_s"])
        frames.append(m[in_window].groupby(["race_id", "athlete_id", "bout"])["hr_bpm"].mean())
    return pd.concat(frames).rename("hr_arrival_bpm")


# Passages au tir par format : nombre de tirs couchés et debout (5 balles chacun)
BOUTS = {"individual": {"prone": 2, "standing": 2},
         "sprint": {"prone": 1, "standing": 1},
         "pursuit": {"prone": 2, "standing": 2}}


def predict_hit(model, athlete_id: str, position: str, hr_pct_max, wind_ms: float) -> pd.DataFrame:
    """Probabilité de toucher prédite (et IC 95 %) pour un athlète, une position,
    une ou plusieurs valeurs de FC à l'arrivée et un vent donné."""
    grid = pd.DataFrame({"athlete_id": athlete_id, "position": position,
                         "hr_pct_max": hr_pct_max, "station_wind_ms": wind_ms})
    pred = model.get_prediction(grid).summary_frame()
    return grid.assign(p=pred["predicted"].values,
                       low=pred["ci_lower"].values, high=pred["ci_upper"].values)


def expected_misses(model, athlete_id: str, fmt: str, hr: dict, wind_ms: float) -> float:
    """Nombre de fautes attendu sur une course : somme sur les passages de 5 x (1 - p).
    hr : FC à l'arrivée (% FC max) par position, ex. {"prone": 86, "standing": 87}."""
    total = 0.0
    for position, n_bouts in BOUTS[fmt].items():
        p = predict_hit(model, athlete_id, position, [hr[position]], wind_ms)["p"].iloc[0]
        total += n_bouts * 5 * (1 - p)
    return total


# Modèle retenu au notebook 04 (étape 4)
FORMULA = "hit ~ C(position) + hr_pct_max:C(position) + station_wind_ms + C(athlete_id):C(position)"


def fit_model(shots: pd.DataFrame, athletes: pd.DataFrame, races: pd.DataFrame):
    """Reconstruit les données balle par balle (FC à l'arrivée en % FC max, vent)
    et ajuste le modèle de tir retenu au notebook 04."""
    import statsmodels.formula.api as smf

    hr = hr_at_arrival(shots).reset_index().merge(athletes[["athlete_id", "hr_max_test_bpm"]], on="athlete_id")
    hr["hr_pct_max"] = hr["hr_arrival_bpm"] / hr["hr_max_test_bpm"] * 100
    data = (shots.merge(hr[["race_id", "athlete_id", "bout", "hr_pct_max"]], on=["race_id", "athlete_id", "bout"])
            .dropna(subset=["hr_pct_max"])
            .merge(races[["race_id", "station_wind_ms"]], on="race_id"))
    return smf.logit(FORMULA, data).fit(disp=0)
