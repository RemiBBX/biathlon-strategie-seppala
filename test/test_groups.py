from biathlon import ATHLETE_ID, load
from biathlon.groups import build_groups


def test_groupes():
    g = build_groups(load.load_standings())
    assert all(ATHLETE_ID not in ids for ids in g.values())
    assert len(g["elite"]) == 10 and len(g["peers"]) == 10
    assert len(g["rivals"]) == 60 - 25 - 1
