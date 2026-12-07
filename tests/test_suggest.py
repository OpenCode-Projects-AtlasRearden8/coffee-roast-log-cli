import pytest

from coffeeroast import store
from coffeeroast.suggest import suggest_next_roast


def _lot(conn, name="Ethiopia Guji", weight=3000.0):
    return store.add_lot(
        conn,
        name=name,
        origin="Ethiopia",
        initial_weight_g=weight,
        process="washed",
    )


def _roast(
    conn,
    lot_id,
    charge,
    drop,
    roast_date,
    first_crack=None,
    total_time=None,
    charge_temp=None,
):
    return store.add_roast(
        conn,
        lot_id=lot_id,
        charge_weight_g=charge,
        drop_weight_g=drop,
        roast_date=roast_date,
        first_crack_sec=first_crack,
        total_time_sec=total_time,
        charge_temp_c=charge_temp,
    )


def _cup(conn, roast_id, score):
    return store.add_cupping(
        conn,
        roast_id=roast_id,
        aroma=score,
        flavor=score,
        acidity=score,
        body=score,
        sweetness=score,
        aftertaste=score,
        balance=score,
        overall=score,
    )


def test_suggest_uses_best_cupped_batch(conn):
    lot_id = _lot(conn)
    first = _roast(conn, lot_id, 250, 215, "2026-01-01", 480, 660)
    best = _roast(conn, lot_id, 250, 212.5, "2026-01-08", 500, 660, 200)
    third = _roast(conn, lot_id, 250, 205, "2026-01-15", 480, 660)
    _cup(conn, first, 7.0)
    _cup(conn, best, 8.25)
    _cup(conn, third, 7.5)

    result = suggest_next_roast(conn, lot_id)

    assert result["sample_size"] == 3
    assert result["cupped_sample_size"] == 3
    assert result["confidence"] == "high"
    assert result["best_roast"]["id"] == best
    text = "\n".join(result["recommendations"])
    assert "Repeat the best cupped baseline" in text
    assert "Keep weight loss near 15.0%" in text
    assert "reasonable range at 24%" in text
    assert "200 C charge temperature" in text
    assert "about 9 more 250 g batches" in text
    assert round(result["avg_weight_loss_pct"], 1) == 15.7


def test_suggest_low_weight_loss_extends_development(conn):
    lot_id = _lot(conn, weight=1000)
    _roast(conn, lot_id, 250, 230, "2026-01-01", 480, 660)
    result = suggest_next_roast(conn, lot_id)
    text = "\n".join(result["recommendations"])
    assert "below the 13-18% heuristic window" in text
    assert "Extend total roast time" in text
    assert "No cupping scores yet" in text
    assert "Only one cupped roast" not in text
    assert result["confidence"] == "low"


def test_suggest_high_weight_loss_protects_acidity(conn):
    lot_id = _lot(conn, weight=1000)
    _roast(conn, lot_id, 250, 195, "2026-01-01", 480, 660)
    result = suggest_next_roast(conn, lot_id)
    text = "\n".join(result["recommendations"])
    assert "above the 13-18% heuristic window" in text
    assert "Shorten total roast time" in text


def test_suggest_uses_linked_profile_when_roast_timings_missing(conn):
    lot_id = _lot(conn, weight=1000)
    profile_id = store.add_profile(
        conn,
        name="Profile Fallback",
        charge_temp_c=195,
        first_crack_sec=480,
        development_sec=90,
    )
    store.add_roast(
        conn,
        lot_id=lot_id,
        charge_weight_g=250,
        drop_weight_g=210,
        profile_id=profile_id,
    )
    result = suggest_next_roast(conn, lot_id)
    text = "\n".join(result["recommendations"])
    assert "195 C charge temperature" in text
    assert "linked profile" in text
    assert "Development is only 16% of total time" in text


def test_suggest_without_roasts(conn):
    lot_id = _lot(conn)
    result = suggest_next_roast(conn, lot_id)
    assert result["sample_size"] == 0
    assert "No roasts logged yet" in result["recommendations"][0]
    assert result["best_roast"] is None


def test_suggest_reports_upward_trend(conn):
    lot_id = _lot(conn)
    scores = [6.0, 6.0, 9.0, 9.0]
    for index, score in enumerate(scores):
        roast_id = _roast(
            conn,
            lot_id,
            100,
            85,
            f"2026-01-0{index + 1}",
            480,
            660,
        )
        _cup(conn, roast_id, score)
    result = suggest_next_roast(conn, lot_id)
    assert "trending up" in result["trend"]


def test_suggest_scoped_to_one_lot(conn):
    first_lot = _lot(conn, name="First", weight=1000)
    second_lot = _lot(conn, name="Second", weight=1000)
    _roast(conn, first_lot, 250, 210, "2026-01-01")
    _roast(conn, second_lot, 250, 205, "2026-01-02")
    result = suggest_next_roast(conn, second_lot)
    assert result["sample_size"] == 1
    assert result["scope"].startswith("Second")
    assert result["green_remaining_g"] == 750.0


def test_suggest_missing_lot(conn):
    with pytest.raises(store.RoastLogError, match="does not exist"):
        suggest_next_roast(conn, 42)
