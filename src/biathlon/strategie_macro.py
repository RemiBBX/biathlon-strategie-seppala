"""Notebook 03 — stratégie macro : variables dérivées des résultats, des tirs et des séries temporelles.

Idée centrale : décomposer le temps de course en trois parts
    temps officiel = ski + temps au pas de tir + pénalités
pour savoir où un athlète gagne ou perd du temps.
"""

import pandas as pd

from biathlon import load

INDIVIDUAL_PENALTY_S = 60.0  # règlement : 60 s par faute, pas de tour de pénalité
PENALTY_LOOP_S = 19.5        # coût mesuré d'un tour de pénalité (notebook 03)
PENALTY_S = {"individual": INDIVIDUAL_PENALTY_S, "sprint": PENALTY_LOOP_S, "pursuit": PENALTY_LOOP_S}


def range_time_per_race(shots: pd.DataFrame) -> pd.Series:
    """Temps total passé au pas de tir par (course, athlète).
    range_time_s est répété sur les 5 balles d'un passage : on dédoublonne."""
    bouts = shots.drop_duplicates(["race_id", "athlete_id", "bout"])
    return bouts.groupby(["race_id", "athlete_id"])["range_time_s"].sum().rename("range_s")


def race_table(results: pd.DataFrame, races: pd.DataFrame, shots: pd.DataFrame,
               sites: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (course, athlète classé) avec conditions et temps de tir."""
    fin = results[results["status"] == "FIN"]
    return (
        fin.merge(races, on="race_id", how="left")
        .merge(sites[["site", "stadium_altitude_m"]], on="site", how="left")
        .join(range_time_per_race(shots), on=["race_id", "athlete_id"])
        .assign(off_range_s=lambda d: d["time_s"] - d["range_s"])
    )


def penalty_seconds(race_ids) -> pd.Series:
    """Secondes passées dans la boucle de pénalité, par (course, athlète).

    Mesure directe dans les séries 1 Hz : 1 ligne = 1 seconde, on compte
    les lignes du secteur 'penalty'. Les athlètes sans pénalité n'apparaissent pas.
    """
    frames = []  
    for race_id in race_ids: 
        # Lecture des séries temporelles : 3 colonnes seulement (sur 9) pour rester léger
        ts = load.load_timeseries(race_id, columns=["race_id", "athlete_id", "sector"])
        frames.append(
            ts[ts["sector"] == "penalty"]  # on garde les secondes passées en pénalité
            .groupby(["race_id", "athlete_id"])  # on regroupe par athlète (dans cette course)
            .size()  
        )
        
    return pd.concat(frames).rename("penalty_s")  # on empile les résultats en une seule Series


def add_ski_time(table: pd.DataFrame, penalty_s: pd.Series) -> pd.DataFrame:
    """Temps de ski pur et écart au médian de la course (en %, négatif = plus rapide).

    ski = temps hors pas de tir − pénalités, avec les pénalités MESURÉES
    (secondes dans la boucle, cf. penalty_seconds) ; en Individuelle il n'y a
    pas de boucle : on retire 60 s par faute (règlement).
    """
    # Athlètes absents de penalty_s = aucune seconde en boucle
    t = table.join(penalty_s, on=["race_id", "athlete_id"]).fillna({"penalty_s": 0})
    individual = t["format"] == "individual"
    penalties = t["penalty_s"].where(~individual, INDIVIDUAL_PENALTY_S * t["misses_total"])
    t["ski_s"] = t["off_range_s"] - penalties

    # Écart au médian de la course : neutralise parcours et météo du jour
    median = t.groupby("race_id")["ski_s"].transform("median")
    return t.assign(ski_gap_pct=(t["ski_s"] / median - 1) * 100)


def ski_table(tables: dict) -> pd.DataFrame:
    """Table des courses de la saison avec le temps de ski (race_table puis add_ski_time) :
    une ligne par (course, athlète classé)."""
    races = tables["races"]
    table = race_table(tables["results"], races, tables["shots"], tables["sites"])
    return add_ski_time(table, penalty_seconds(races["race_id"]))


def athlete_profile(table: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par athlète : vitesse de ski, précision couché/debout, temps au tir."""
    acc = shots.groupby(["athlete_id", "position"])["hit"].mean().unstack()
    bouts = shots.drop_duplicates(["race_id", "athlete_id", "bout"])
    return pd.DataFrame({
        "ski_gap_pct": table.groupby("athlete_id")["ski_gap_pct"].mean(),
        "prone": acc["prone"],
        "standing": acc["standing"],
        "accuracy": shots.groupby("athlete_id")["hit"].mean(),
        "range_s": bouts.groupby("athlete_id")["range_time_s"].median(),
    })


def sprint_to_pursuit(table: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (étape, athlète) : rang au Sprint, rang et points en Poursuite."""
    sp = table.loc[table["format"] == "sprint", ["stage", "athlete_id", "rank"]]
    pu = table.loc[table["format"] == "pursuit", ["stage", "athlete_id", "rank", "points"]]
    m = sp.merge(pu, on=["stage", "athlete_id"], suffixes=("_sprint", "_pursuit"))
    return m.assign(places_gained=m["rank_sprint"] - m["rank_pursuit"])


def label_groups(athlete_ids: pd.Index, groups: dict[str, list[str]],
                 athlete_id: str) -> pd.Series:
    """Étiquette de groupe par athlète pour les graphiques : 'Seppälä', 'Élite (top 10)', 'Proches (10)',
    et 'Peloton' pour les autres (le groupe Peloton des tableaux, lui, contient tous les athlètes sauf lui)."""
    lab = pd.Series("Peloton", index=athlete_ids)
    lab[lab.index.isin(groups["peers"])] = "Proches (10)"
    lab[lab.index.isin(groups["elite"])] = "Élite (top 10)"
    lab[lab.index == athlete_id] = "Seppälä"
    return lab
