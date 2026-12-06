"""Chargement des données brutes."""

import json
from pathlib import Path

import pandas as pd

# Racine du projet = deux dossiers au-dessus de ce fichier (src/biathlon/load.py)
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"


def load_athletes() -> pd.DataFrame:
    return pd.read_csv(DATA / "athletes.csv")


def load_sites() -> pd.DataFrame:
    return pd.read_csv(DATA / "sites.csv")


def load_races() -> pd.DataFrame:
    # parse_dates : la colonne 'date' devient un vrai type date (pas du texte)
    return pd.read_csv(DATA / "races.csv", parse_dates=["date"])


def load_results() -> pd.DataFrame:
    return pd.read_csv(DATA / "results.csv")


def load_shots() -> pd.DataFrame:
    return pd.read_csv(DATA / "shots.csv")


def load_standings() -> pd.DataFrame:
    return pd.read_csv(DATA / "standings_before_final.csv")


def load_morning_hr() -> pd.DataFrame:
    return pd.read_csv(DATA / "morning_hr.csv", parse_dates=["date"])


def load_course_profiles() -> pd.DataFrame:
    return pd.read_csv(DATA / "course_profiles.csv")


def load_timeseries(race_id: str, columns: list[str] | None = None) -> pd.DataFrame:
    """Série 1 Hz d'UNE course (ex. 'R01'). Nécessite pyarrow ou fastparquet.
    On charge course par course : les 36 fichiers font ~84 Mo compressés,
    bien plus une fois en mémoire. C'est pourquoi on ne charge que les colonnes
    nécessaires."""
    return pd.read_parquet(DATA / "timeseries" / f"{race_id}.parquet", columns=columns)


def load_final_week() -> dict:
    """Programme, météo prévue, règles et situation des coureurs A, B, C."""
    with open(DATA / "final_week.json", encoding="utf-8") as f:
        return json.load(f)


def load_all() -> dict[str, pd.DataFrame]:
    """Toutes les tables CSV (pas les séries temporelles), indexées par nom."""
    return {
        "athletes": load_athletes(),
        "races": load_races(),
        "results": load_results(),
        "shots": load_shots(),
        "standings": load_standings(),
        "morning_hr": load_morning_hr(),
        "sites": load_sites(),
        "course_profiles": load_course_profiles(),
    }
