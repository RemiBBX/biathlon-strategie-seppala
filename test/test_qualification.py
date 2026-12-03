from biathlon import load, qualification


def _table():
    return qualification.weekend_table(load.load_results(), load.load_races())


def test_seuils_connus():
    t = _table()
    seuils = t[t.eligible_rank == 5].set_index("stage")["stage_points"]
    assert len(seuils) == 9
    assert seuils.min() == 42 and seuils.max() == 68
    assert round(seuils.mean(), 1) == 51.2


def test_seppala_une_seule_qualification():
    t = _table()
    sep = t[t.athlete_id == "ATH883"]
    assert sep["qualified_ms"].sum() == 1
    s4 = sep[sep.stage == 4].iloc[0]
    assert s4.stage_points == 45 and s4.qualified_ms


def test_30_qualifies_par_etape():
    t = _table()
    assert (t.groupby("stage")["qualified_ms"].sum() == 30).all()