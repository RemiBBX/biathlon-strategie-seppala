import numpy as np
import pandas as pd

from biathlon import load, modele_tir, simulateur


def test_tirage_des_parametres():
    """Le tirage ne change que le niveau de ski, et le modèle tiré garde l'original intact."""
    tables = load.load_all()
    params = simulateur.athlete_params(tables)
    rng = np.random.default_rng(0)
    drawn = simulateur.drawn_params(params, rng)
    changed = [c for c in params.columns if not np.allclose(params[c], drawn[c], equal_nan=True)]
    assert sorted(changed) == sorted(f"ski_mean_{f}" for f in simulateur.FORMATS)

    model = modele_tir.fit_model(tables["shots"], tables["athletes"], tables["races"])
    before = model.params.copy()
    simulateur.drawn_model(model, rng)
    assert np.allclose(model.params, before)



def _params(n: int, ski_mean=None) -> pd.DataFrame:
    """Athlètes synthétiques : niveau de ski donné, aucune variabilité, 40 s au tir."""
    ski_mean = np.arange(n, dtype=float) if ski_mean is None else np.asarray(ski_mean, dtype=float)
    cols = {}
    for f in simulateur.FORMATS:
        cols[f"ski_mean_{f}"] = ski_mean
        cols[f"ski_sd_{f}"] = np.zeros(n)
    cols["range_prone"] = cols["range_standing"] = np.full(n, 40.0)
    return pd.DataFrame(cols, index=[f"A{k}" for k in range(n)])


def _hit(params: pd.DataFrame, p: float) -> pd.DataFrame:
    return pd.DataFrame({"prone": p, "standing": p}, index=params.index)


def test_points_du_bareme():
    """Rang 1 à 3 selon le barème, 0 au-delà du dernier rang qui marque."""
    ranks = np.array([[1, 2, 3, 5]])
    assert simulateur.points_from_rank(ranks, [10, 8, 6]).tolist() == [[10, 8, 6, 0]]


def test_course_sans_hasard():
    """Sans variabilité ni faute, le classement suit le niveau de ski ; tout raté coûte 60 s par faute en Individuelle."""
    params = _params(3)
    rng = np.random.default_rng(0)
    clean = simulateur.simulate_race("individual", params, _hit(params, 1.0), 1000.0, 5, rng)
    assert (clean["misses"] == 0).all()
    assert clean["rank"][0].tolist() == [1, 2, 3]

    all_missed = simulateur.simulate_race("individual", params, _hit(params, 0.0), 1000.0, 5, rng)
    assert (all_missed["misses"] == 20).all()
    assert np.allclose(all_missed["time"] - clean["time"], 20 * simulateur.INDIVIDUAL_PENALTY_S)

    sprint = simulateur.simulate_race("sprint", params, _hit(params, 0.0), 1000.0, 5, rng,
                                      miss_reduction=np.array([0, 3, 50]))
    assert sprint["misses"][0].tolist() == [10, 7, 0]  # jamais sous 0


def test_week_end_30_qualifies_et_depart_poursuite():
    """30 qualifiés par simulation ; en Poursuite, le retard du Sprint est conservé au départ."""
    params = _params(40)
    hit = {f: _hit(params, 1.0) for f in simulateur.FORMATS}
    base_ski = pd.Series({"individual": 3000.0, "sprint": 1500.0, "pursuit": 1800.0})
    general = pd.Series(np.zeros(40), index=params.index)
    out = simulateur.simulate_weekend(params, hit, base_ski, general, list(range(40, 0, -1)), 10,
                                      np.random.default_rng(1))
    assert (out["qualified"].sum(axis=1) == 30).all()
    # Sans hasard, le meilleur skieur gagne les trois courses
    assert all((out["rank"][f][:, 0] == 1).all() for f in simulateur.FORMATS)


def test_rang_cible():
    """Le rang cible est le pire rang dont la probabilité locale atteint le niveau demandé."""
    rank = np.repeat(np.arange(1, 41), 300)
    qualified = rank <= 20  # qualifié si et seulement si top 20
    target = simulateur.rank_target(qualified, np.ones_like(rank, dtype=bool), rank, 0.5)
    assert 18 <= target <= 20


def test_modele_tire_change_les_predictions():
    """Le modèle aux coefficients tirés prédit autre chose que le modèle estimé."""
    tables = load.load_all()
    model = modele_tir.fit_model(tables["shots"], tables["athletes"], tables["races"])
    params = simulateur.athlete_params(tables)
    drawn = simulateur.drawn_model(model, np.random.default_rng(3))
    a = simulateur.hit_probabilities(model, params, 3.0)
    b = simulateur.hit_probabilities(drawn, params, 3.0)
    assert not np.allclose(a.values, b.values)
