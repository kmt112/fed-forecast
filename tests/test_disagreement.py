from fedcast import disagreement


def _fc(ours, futures, pm=None):
    models = {"market_implied": {"probabilities": futures}}
    if pm is not None:
        models["prediction_market"] = {"probabilities": pm}
    return {"human_adjusted": ours, "machine_only": ours, "models": models}


FUTURES = {"-50": 0.0, "-25": 0.0, "0": 0.0, "25": 0.957, "50": 0.043}


def test_same_centre_wider_spread_is_flagged_as_spread():
    ours = {"-50": 0.005, "-25": 0.008, "0": 0.084, "25": 0.754, "50": 0.149}
    d = disagreement.compute(_fc(ours, FUTURES))
    f = d["futures"]
    assert f["flag"] and f["kind"] == "spread"
    assert f["largest"]["outcome"] == 25 and f["largest"]["gap_pp"] == -20.3
    assert [r["outcome"] for r in f["rows"] if r["flag"]] == [0, 25, 50]
    assert abs(f["expected_bp"]["fedcast"] - f["expected_bp"]["market"]) < disagreement.DIRECTION_BP
    assert "wider spread" in disagreement.sentence(d)


def test_different_expected_move_is_flagged_as_direction():
    ours = {"-50": 0.0, "-25": 0.0, "0": 0.60, "25": 0.40, "50": 0.0}
    f = disagreement.compute(_fc(ours, FUTURES))["futures"]
    assert f["flag"] and f["kind"] == "direction"


def test_close_forecast_is_not_flagged():
    ours = {"-50": 0.0, "-25": 0.0, "0": 0.02, "25": 0.94, "50": 0.04}
    d = disagreement.compute(_fc(ours, FUTURES))
    assert not d["futures"]["flag"] and d["futures"]["kind"] == "none"
    assert "within" in disagreement.sentence(d)


def test_prediction_market_is_optional_and_gaps_sum_to_zero():
    ours = {"-50": 0.005, "-25": 0.008, "0": 0.084, "25": 0.754, "50": 0.149}
    assert disagreement.compute(_fc(ours, FUTURES))["prediction_market"] is None
    pm = {"-50": 0.0005, "-25": 0.0005, "0": 0.0105, "25": 0.9501, "50": 0.0384}
    d = disagreement.compute(_fc(ours, FUTURES, pm))
    assert d["prediction_market"]["flag"]
    assert abs(sum(r["gap_pp"] for r in d["futures"]["rows"])) < 0.3


def test_no_futures_read_gives_none():
    assert disagreement.compute({"human_adjusted": {}, "models": {}}) is None
    assert "nothing to compare" in disagreement.sentence(None)
