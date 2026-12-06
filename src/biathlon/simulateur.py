"""Notebook 06 — simulateur de la semaine finale (Monte-Carlo).

Chaque athlète est décrit par quelques paramètres mesurés sur la saison ;
on tire au hasard la forme du jour et chaque balle, puis on classe.
"""

import copy

import numpy as np
import pandas as pd
from scipy import stats

from biathlon import modele_tir, objective, strategie_macro


def athlete_params(tables: dict) -> pd.DataFrame:
    """Paramètres de chaque athlète, mesurés sur l'Individuelle, le Sprint et la Poursuite de la saison.

    - ski_mean_{format}, ski_sd_{format}, ski_n_{format} : moyenne, écart-type et nombre de courses
      de son temps de ski en % d'écart au médian de la course, par format
    - range_prone, range_standing : temps médian passé au pas de tir (s), couché et debout
    - hr_prone, hr_standing : FC médiane à l'arrivée au tir (% FC max), entrée du modèle de tir
    """
    shots = tables["shots"]
    formats = ["individual", "sprint", "pursuit"]

    # Ski : écart au médian de chaque course (notebook 03)
    table = strategie_macro.ski_table(tables)
    table = table[table["format"].isin(formats)]
    ski = table.groupby(["athlete_id", "format"])["ski_gap_pct"].agg(ski_mean="mean", ski_sd="std", ski_n="count").unstack()
    ski.columns = [f"{stat}_{fmt}" for stat, fmt in ski.columns]

    # Temps au tir et FC à l'arrivée, par position
    bouts = shots.drop_duplicates(["race_id", "athlete_id", "bout"])
    range_time = bouts.groupby(["athlete_id", "position"])["range_time_s"].median().unstack().add_prefix("range_")
    hr = (modele_tir.hr_at_arrival(shots).reset_index()
          .merge(bouts[["race_id", "athlete_id", "bout", "position"]], on=["race_id", "athlete_id", "bout"])
          .merge(tables["athletes"][["athlete_id", "hr_max_test_bpm"]], on="athlete_id"))
    hr["hr_pct"] = hr["hr_arrival_bpm"] / hr["hr_max_test_bpm"] * 100
    hr = hr.groupby(["athlete_id", "position"])["hr_pct"].median().unstack().add_prefix("hr_")

    return ski.join(range_time).join(hr)


def base_ski_seconds(tables: dict) -> pd.Series:
    """Temps de ski du coureur médian, par format (s) : l'échelle qui convertit les % en secondes."""
    table = strategie_macro.ski_table(tables)
    return table.groupby("format")["ski_s"].median()


def hit_probabilities(model, params: pd.DataFrame, wind_ms: float) -> pd.DataFrame:
    """Probabilité de toucher de chaque athlète, couché et debout, avec sa FC habituelle et un vent donné."""
    out = {}
    for position in ["prone", "standing"]:
        grid = pd.DataFrame({"athlete_id": params.index, "position": position,
                             "hr_pct_max": params[f"hr_{position}"].values, "station_wind_ms": wind_ms})
        out[position] = model.predict(grid).values
    return pd.DataFrame(out, index=params.index)


PENALTY_LOOP_S = strategie_macro.PENALTY_LOOP_S              # coût mesuré d'un tour de pénalité (notebook 03)
INDIVIDUAL_PENALTY_S = strategie_macro.INDIVIDUAL_PENALTY_S  # Individuelle : 60 s par faute (règlement)
SHOTS_PER_BOUT = 5


def simulate_race(fmt: str, params: pd.DataFrame, hit: pd.DataFrame, base_ski_s: float,
                  n_sims: int, rng: np.random.Generator, start_gap_s=None, time_adjust_s=None,
                  miss_reduction=None) -> dict:
    """Simule une course n_sims fois pour tous les athlètes de `params`.

    Renvoie un dictionnaire de tableaux (n_sims x athlètes) : temps (s), fautes, rang.
    - start_gap_s : retard au départ (Poursuite : écarts du Sprint), ajouté au temps
    - time_adjust_s : secondes ajoutées à certains athlètes (pour tester un levier)
    - miss_reduction : fautes retirées à certains athlètes (sans descendre sous 0)
    """
    n_athletes = len(params)
    # Ski : niveau habituel + forme du jour, tirée au hasard
    gap_pct = (params[f"ski_mean_{fmt}"].values
               + params[f"ski_sd_{fmt}"].values * rng.standard_normal((n_sims, n_athletes)))
    ski = base_ski_s * (1 + gap_pct / 100)

    # Tir : chaque passage = 5 balles, touchées avec la probabilité de l'athlète.
    # Un seul tirage uniforme par athlète et par position, converti en nombre de fautes (loi binomiale) :
    # deux versions d'un même athlète voient le même tirage, et une meilleure probabilité
    # ne peut que donner autant ou moins de fautes.
    misses = np.zeros((n_sims, n_athletes), dtype=int)
    range_s = np.zeros(n_athletes)
    for position, n_bouts in modele_tir.BOUTS[fmt].items():
        n_shots = n_bouts * SHOTS_PER_BOUT
        u = rng.random((n_sims, n_athletes))
        misses += stats.binom.ppf(u, n_shots, 1 - hit[position].values).astype(int)
        range_s += n_bouts * params[f"range_{position}"].values
    if miss_reduction is not None:
        misses = np.maximum(misses - miss_reduction, 0)

    penalty = misses * (INDIVIDUAL_PENALTY_S if fmt == "individual" else PENALTY_LOOP_S)
    time = ski + range_s + penalty
    if start_gap_s is not None:
        time = time + start_gap_s
    if time_adjust_s is not None:
        time = time + time_adjust_s

    rank = time.argsort(axis=1).argsort(axis=1) + 1  # 1 = vainqueur
    return {"time": time, "misses": misses, "rank": rank}


def points_from_rank(rank: np.ndarray, points_by_rank: list[int]) -> np.ndarray:
    """Points d'étape selon le barème (0 au-delà du dernier rang qui marque)."""
    table = np.zeros(rank.max() + 1, dtype=int)
    table[1:len(points_by_rank) + 1] = points_by_rank
    return table[rank]


def simulate_weekend(params: pd.DataFrame, hit: dict, base_ski: pd.Series, general_points: pd.Series,
                     points_by_rank: list[int], n_sims: int, rng: np.random.Generator,
                     time_adjust: dict | None = None, miss_reduction: dict | None = None) -> dict:
    """Simule Individuelle, Sprint et Poursuite, puis la qualification à la Mass Start.

    - hit : probabilités de toucher par format (sortie de hit_probabilities)
    - general_points : points au général avant la finale, même ordre que params
    - time_adjust : secondes ajoutées par format, ex. {"individual": tableau par athlète}
    - miss_reduction : fautes retirées par format, même forme que time_adjust
    Renvoie les rangs par course, les points de l'étape et la qualification (n_sims x athlètes).
    """
    time_adjust = time_adjust or {}
    miss_reduction = miss_reduction or {}
    out = {}
    for fmt in ["individual", "sprint", "pursuit"]:
        gap = None
        if fmt == "pursuit":  # départ avec les écarts du Sprint, arrondis à 0,1 s
            sprint_time = out["sprint"]["time"]
            gap = np.round(sprint_time - sprint_time.min(axis=1, keepdims=True), 1)
        out[fmt] = simulate_race(fmt, params, hit[fmt], base_ski[fmt], n_sims, rng,
                                 start_gap_s=gap, time_adjust_s=time_adjust.get(fmt),
                                 miss_reduction=miss_reduction.get(fmt))

    weekend_points = sum(points_from_rank(out[f]["rank"], points_by_rank) for f in ["individual", "sprint", "pursuit"])

    # Qualification : top 25 du général mis à jour, puis 5 meilleurs aux points de l'étape parmi les autres
    general = general_points.values + weekend_points
    tie_break = rng.random(general.shape) * 1e-3  # départage des égalités au hasard
    general_rank = (-(general + tie_break)).argsort(axis=1).argsort(axis=1) + 1
    top25 = general_rank <= 25
    others_points = np.where(top25, -1, weekend_points + tie_break)
    others_rank = (-others_points).argsort(axis=1).argsort(axis=1) + 1
    qualified = top25 | (others_rank <= 5)

    return {"rank": {f: out[f]["rank"] for f in out}, "misses": {f: out[f]["misses"] for f in out},
            "weekend_points": weekend_points, "top25": top25, "qualified": qualified}


def validate_season(tables: dict, params: pd.DataFrame, base_ski: pd.Series, model, points_by_rank: list[int],
                    athlete_id: str, n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Rejoue chaque week-end de la saison (avec son vent réel) et compare au réel.

    Pour chaque format : rang moyen et écart-type du rang de l'athlète, écart-type médian du rang
    dans le peloton ; plus les points par week-end de l'athlète.
    """
    races, results = tables["races"], tables["results"]
    formats = ["individual", "sprint", "pursuit"]
    real = results.merge(races[["race_id", "format", "stage"]], on="race_id")
    real = real[real["format"].isin(formats)]
    i = list(params.index).index(athlete_id)

    sim_rank = {f: [] for f in formats}
    sim_field_sd = {f: [] for f in formats}
    sim_points = []
    no_points = pd.Series(0, index=params.index)
    for _, stage in races[races["format"].isin(formats)].groupby("stage"):
        wind = dict(zip(stage["format"], stage["station_wind_ms"]))
        hit = {f: hit_probabilities(model, params, wind[f]) for f in formats}
        out = simulate_weekend(params, hit, base_ski, no_points, points_by_rank, n_sims, rng)
        for f in formats:
            sim_rank[f].append(out["rank"][f][:, i])
            sim_field_sd[f].append(out["rank"][f].std(axis=0))
        sim_points.append(out["weekend_points"][:, i])

    rows = {}
    mine = real[real["athlete_id"] == athlete_id]
    field_sd = real.groupby(["athlete_id", "format"])["rank"].std().groupby("format").median()
    for f in formats:
        ranks = np.concatenate(sim_rank[f])
        rows[f"Rang moyen, {f}"] = (mine.loc[mine["format"] == f, "rank"].mean(), ranks.mean())
        rows[f"Écart-type du rang, {f}"] = (mine.loc[mine["format"] == f, "rank"].std(), ranks.std())
        rows[f"Écart-type du rang, peloton (médiane), {f}"] = (field_sd[f], np.median(np.mean(sim_field_sd[f], axis=0)))
    points = np.concatenate(sim_points)
    real_points = mine.groupby("stage")["points"].sum()
    rows["Points par week-end, moyenne"] = (real_points.mean(), points.mean())
    rows["Points par week-end, écart-type"] = (real_points.std(), points.std())
    return pd.DataFrame(rows, index=["Réel", "Simulé"]).T.round(1)


def calibration_season(tables: dict, params: pd.DataFrame, base_ski: pd.Series, model, points_by_rank: list[int],
                       n_sims: int, rng: np.random.Generator) -> pd.DataFrame:
    """Rejoue chaque étape de la saison pour tous les athlètes et compare la probabilité simulée
    de qualification à la qualification réelle.

    Chaque étape part du général réel d'avant l'étape (toutes courses précédentes, Mass Start incluse)
    et du vent réel de ses courses. Renvoie une ligne par (étape, athlète) : p_sim, qualified (réel).
    """
    races, results = tables["races"], tables["results"]
    data = results.merge(races[["race_id", "stage", "format"]], on="race_id")
    data["points"] = data["points"].fillna(0)
    real = objective.weekend_table(results, races).set_index(["stage", "athlete_id"])["qualified_ms"]

    frames = []
    for stage, group in races[races["format"].isin(FORMATS)].groupby("stage"):
        wind = dict(zip(group["format"], group["station_wind_ms"]))
        before = data[data["stage"] < stage].groupby("athlete_id")["points"].sum()
        general = before.reindex(params.index, fill_value=0)
        hit = {f: hit_probabilities(model, params, wind[f]) for f in FORMATS}
        out = simulate_weekend(params, hit, base_ski, general, points_by_rank, n_sims, rng)
        frames.append(pd.DataFrame({"stage": stage, "athlete_id": params.index,
                                    "p_sim": out["qualified"].mean(axis=0)}))
    calib = pd.concat(frames, ignore_index=True)
    calib["qualified"] = real.reindex(pd.MultiIndex.from_frame(calib[["stage", "athlete_id"]])).fillna(False).astype(int).values
    return calib


def qualification_bar(sim: dict, athlete_id_index: int) -> np.ndarray:
    """Barre à franchir dans chaque simulation : points d'étape du 5e meilleur hors top 25, l'athlète exclu."""
    others = np.where(sim["top25"], -1, sim["weekend_points"])
    others[:, athlete_id_index] = -1
    return np.sort(others, axis=1)[:, -5]


def qualification_curve(bar: np.ndarray, max_points: int = 300) -> pd.Series:
    """Probabilité de qualification selon le total de points d'étape de l'athlète.

    Il passe si son total dépasse la barre ; en cas d'égalité, une chance sur deux.
    """
    totals = np.arange(max_points + 1)
    p = [(bar < t).mean() + 0.5 * (bar == t).mean() for t in totals]
    return pd.Series(p, index=totals)


def worst_rank_needed(points_before: int, curve: pd.Series, points_by_rank: list[int], level: float):
    """Pire rang qui suffit encore sur la dernière course pour atteindre la probabilité `level`.

    Renvoie un entier, ou "tout rang" si les points déjà acquis suffisent, ou None si aucun rang ne suffit.
    """
    if curve[points_before] >= level:
        return "tout rang"
    for rank in range(len(points_by_rank), 0, -1):  # du 40e vers le 1er
        if curve[points_before + points_by_rank[rank - 1]] >= level:
            return rank
    return None


APPROACH_COST_S = 1.8  # secondes perdues par point de FC en moins, en ralentissant sur les 30 dernières s (notebook 05)
FORMATS = ["individual", "sprint", "pursuit"]


def lever(model, params: pd.DataFrame, wind: dict, athlete_id: str,
          breathing: dict | None = None, slowing: dict | None = None, one_miss_less=(),
          hit_gain: dict | None = None) -> dict:
    """Traduit un levier en entrées du simulateur ; seul `athlete_id` change, les autres courent comme d'habitude.

    - breathing : points de FC en moins sans perte de temps, ex. {("individual", "standing"): 2}
    - slowing : points de FC en moins en ralentissant à l'approche, APPROACH_COST_S par point et par passage
    - one_miss_less : formats où l'athlète fait une faute de moins
    - hit_gain : points de réussite ajoutés à sa probabilité de toucher, couché et debout, ex. {"sprint": 0.03}
    Renvoie hit, time_adjust et miss_reduction, à passer à simulate_weekend.
    """
    breathing, slowing, hit_gain = breathing or {}, slowing or {}, hit_gain or {}
    i = list(params.index).index(athlete_id)
    hit, time_adjust, miss_reduction = {}, {}, {}
    for fmt in FORMATS:
        p = params.copy()
        extra_s = 0.0
        for position, n_bouts in modele_tir.BOUTS[fmt].items():
            drop = breathing.get((fmt, position), 0) + slowing.get((fmt, position), 0)
            p.loc[athlete_id, f"hr_{position}"] -= drop
            extra_s += slowing.get((fmt, position), 0) * APPROACH_COST_S * n_bouts
        hit[fmt] = hit_probabilities(model, p, wind[fmt])
        hit[fmt].loc[athlete_id] = (hit[fmt].loc[athlete_id] + hit_gain.get(fmt, 0)).clip(upper=1)
        time_adjust[fmt] = np.zeros(len(params))
        time_adjust[fmt][i] = extra_s
        miss_reduction[fmt] = np.zeros(len(params), dtype=int)
        miss_reduction[fmt][i] = int(fmt in one_miss_less)
    return {"hit": hit, "time_adjust": time_adjust, "miss_reduction": miss_reduction}


def everywhere(points: float, formats=FORMATS, positions=("prone", "standing")) -> dict:
    """Raccourci : `points` de FC en moins sur toutes les combinaisons format x position données."""
    return {(f, pos): points for f in formats for pos in positions}


def race_review(tables: dict) -> pd.DataFrame:
    """Une ligne par (course, athlète) sur l'Individuelle, le Sprint et la Poursuite de la saison.

    Colonnes : rang, points, écart de ski au médian (%), fautes, taux de fautes (% des balles :
    le Sprint n'a que 10 balles contre 20 ailleurs), FC moyenne à l'arrivée au tir (% FC max),
    et pour ces mesures l'écart à la moyenne de l'athlète dans le même format (suffixe _c) :
    on compare ainsi chaque athlète à lui-même.
    """
    shots = tables["shots"]
    table = strategie_macro.ski_table(tables)
    table = table[table["format"].isin(FORMATS)]

    hr = (modele_tir.hr_at_arrival(shots).reset_index()
          .merge(tables["athletes"][["athlete_id", "hr_max_test_bpm"]], on="athlete_id"))
    hr["hr_pct"] = hr["hr_arrival_bpm"] / hr["hr_max_test_bpm"] * 100
    hr = hr.groupby(["race_id", "athlete_id"])["hr_pct"].mean().reset_index()

    # Taux de fautes : rend le Sprint (2 tirs) comparable aux formats à 4 tirs
    n_shots = shots.groupby(["race_id", "athlete_id"]).size().rename("n_shots").reset_index()
    out = table.merge(hr, on=["race_id", "athlete_id"], how="left").merge(n_shots, on=["race_id", "athlete_id"])
    out["miss_pct"] = out["misses_total"] / out["n_shots"] * 100
    out = out[["race_id", "stage", "format", "athlete_id", "rank", "points", "ski_gap_pct",
               "misses_total", "miss_pct", "hr_pct"]]
    for col in ["ski_gap_pct", "misses_total", "miss_pct", "hr_pct"]:
        out[f"{col}_c"] = out[col] - out.groupby(["athlete_id", "format"])[col].transform("mean")
    return out


def correlation_ci(x: pd.Series, y: pd.Series) -> tuple[float, float, float]:
    """Corrélation de Pearson et son intervalle de confiance à 95 % (transformation de Fisher)."""
    r = x.corr(y)
    half = 1.96 / np.sqrt(len(x) - 3)
    return r, np.tanh(np.arctanh(r) - half), np.tanh(np.arctanh(r) + half)


def rank_target(qualified: np.ndarray, condition: np.ndarray, rank: np.ndarray, level: float,
                window: int = 2, min_cases: int = 200):
    """Pire rang qui donne encore une probabilité de qualification d'au moins `level`.

    Pour chaque rang r, on garde les simulations qui vérifient `condition` et où l'athlète finit
    entre r - window et r + window, et on y mesure la probabilité de qualification.
    Exemple : condition = Individuelle entre 16e et 20e, rank = rang en Sprint.
    Renvoie un entier, "tout rang" si même le dernier rang suffit, ou None si aucun rang ne suffit.
    """
    best = None
    last = int(rank.max())
    for r in range(1, last + 1):
        cases = condition & (np.abs(rank - r) <= window)
        if cases.sum() >= min_cases and qualified[cases].mean() >= level:
            best = r
    if best is not None and best >= last - window:
        return "tout rang"
    return best


def drawn_model(model, rng: np.random.Generator):
    """Copie du modèle de tir dont les coefficients sont tirés dans leur loi estimée (normale multivariée)."""
    out = copy.copy(model)
    out._results = copy.copy(model._results)
    out._results.params = rng.multivariate_normal(model.params.values, model.cov_params().values)
    return out


def drawn_params(params: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Paramètres des athlètes avec un niveau de ski tiré autour de sa moyenne (erreur standard = écart-type / racine(n))."""
    out = params.copy()
    for fmt in FORMATS:
        se = params[f"ski_sd_{fmt}"] / np.sqrt(params[f"ski_n_{fmt}"])
        out[f"ski_mean_{fmt}"] = params[f"ski_mean_{fmt}"] + se * rng.standard_normal(len(params))
    return out


def parameter_uncertainty(model, params: pd.DataFrame, base_ski, wind: dict, general_points, points_by_rank,
                          athlete_id: str, strategies: dict, n_draws: int = 200, n_sims: int = 4000,
                          seed: int = 0) -> pd.DataFrame:
    """Probabilité de qualification de l'athlète quand les paramètres estimés sont incertains.

    À chaque tirage : coefficients du modèle de tir et niveaux de ski de tous les athlètes tirés dans
    leur loi estimée, puis n_sims week-ends simulés pour chaque stratégie (mêmes week-ends pour toutes).
    Renvoie un tableau (tirages x stratégies) de probabilités de qualification.
    """
    rng = np.random.default_rng(seed)
    i = list(params.index).index(athlete_id)
    rows = []
    for _ in range(n_draws):
        model_b, params_b = drawn_model(model, rng), drawn_params(params, rng)
        sim_seed = int(rng.integers(1_000_000_000))
        row = {}
        for name, kwargs in strategies.items():
            lv = lever(model_b, params_b, wind, athlete_id, **kwargs)
            sim = simulate_weekend(params_b, lv["hit"], base_ski, general_points, points_by_rank, n_sims,
                                   np.random.default_rng(sim_seed),
                                   time_adjust=lv["time_adjust"], miss_reduction=lv["miss_reduction"])
            row[name] = sim["qualified"][:, i].mean()
        rows.append(row)
    return pd.DataFrame(rows)
