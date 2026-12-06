"""Les données brutes doivent passer les contrôles de cohérence."""

from biathlon import audit, load

RESULTS = load.load_results()
RACES = load.load_races()


def test_fautes_par_passage():
    assert audit.misses_sum_mismatch(RESULTS).empty


def test_points_bareme():
    points = load.load_final_week()["rules"]["points_by_rank"]
    assert audit.points_mismatch(RESULTS, points).empty


def test_balles_coherentes_avec_resultats():
    assert audit.shots_vs_results_mismatch(RESULTS, load.load_shots()).empty


def test_rangs_coherents_avec_temps():
    assert audit.rank_time_mismatch(RESULTS, RACES).empty
