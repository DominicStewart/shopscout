from app.optimizer import build_plans

TRAVEL = {"aldi": 20.0, "tesco": 8.0}

def test_single_store_winner():
    prices = {"milk": {"aldi": 1.0, "tesco": 1.1}, "bread": {"aldi": 0.6, "tesco": 0.7}}
    plans = build_plans(prices, {"aldi": 5.0, "tesco": 5.0}, time_value_per_hour=12)
    assert plans[0].stores == ["aldi"]

def test_split_beats_single_when_time_cheap():
    prices = {"a": {"aldi": 1.0, "tesco": 5.0}, "b": {"aldi": 5.0, "tesco": 1.0}}
    plans = build_plans(prices, {"aldi": 5.0, "tesco": 5.0}, time_value_per_hour=1)
    assert sorted(plans[0].stores) == ["aldi", "tesco"]

def test_time_value_flips_winner():
    prices = {"a": {"aldi": 1.0, "tesco": 5.0}, "b": {"aldi": 5.0, "tesco": 1.0}}
    plans = build_plans(prices, TRAVEL, time_value_per_hour=60)
    assert len(plans[0].stores) == 1  # travel now too expensive for the split

def test_missing_item_penalised_not_dropped():
    prices = {"caviar": {"waitrose": 9.0}, "milk": {"aldi": 1.0, "waitrose": 1.4}}
    plans = build_plans(prices, {"aldi": 5.0, "waitrose": 5.0}, time_value_per_hour=12)
    aldi_only = next(p for p in plans if p.stores == ["aldi"])
    assert "caviar" in aldi_only.missing and aldi_only.basket_total >= 9.0 + 1.0
