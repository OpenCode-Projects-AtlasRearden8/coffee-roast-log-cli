import pytest

from coffeeroast import store


def _lot(conn, weight=1000.0):
    return store.add_lot(
        conn,
        name="Ethiopia Guji",
        origin="Ethiopia",
        initial_weight_g=weight,
        process="washed",
        varietal="Heirloom",
        harvest_year=2025,
        purchase_date="2026-01-15",
        notes="floral",
    )


def test_add_and_list_lot(conn):
    lot_id = _lot(conn)
    lot = store.get_lot(conn, lot_id)
    assert lot["name"] == "Ethiopia Guji"
    assert lot["initial_weight_g"] == 1000.0
    assert lot["remaining_weight_g"] == 1000.0
    assert lot["purchase_date"] == "2026-01-15"
    assert lot["created_at"]
    listed = store.list_lots(conn)
    assert len(listed) == 1
    assert listed[0]["roast_count"] == 0
    assert listed[0]["green_used_g"] == 0


def test_add_lot_validates_weight_and_year(conn):
    with pytest.raises(store.RoastLogError, match="greater than zero"):
        store.add_lot(conn, name="Bad", origin="Nowhere", initial_weight_g=0)
    with pytest.raises(store.RoastLogError, match="harvest year"):
        store.add_lot(
            conn,
            name="Bad",
            origin="Nowhere",
            initial_weight_g=500,
            harvest_year=1200,
        )
    with pytest.raises(store.RoastLogError, match="lot name"):
        store.add_lot(conn, name="  ", origin="Nowhere", initial_weight_g=500)


def test_adjust_lot_remaining(conn):
    lot_id = _lot(conn)
    store.adjust_lot(conn, lot_id, 321.5)
    assert store.get_lot(conn, lot_id)["remaining_weight_g"] == 321.5
    with pytest.raises(store.RoastLogError, match="cannot be negative"):
        store.adjust_lot(conn, lot_id, -1)


def test_missing_lot_raises(conn):
    with pytest.raises(store.RoastLogError, match="does not exist"):
        store.get_lot(conn, 99)


def test_roast_deducts_green_weight_and_computes_loss(conn):
    lot_id = _lot(conn)
    roast_id = store.add_roast(
        conn,
        lot_id=lot_id,
        charge_weight_g=250,
        drop_weight_g=210,
        roast_date="2026-02-01",
        charge_temp_c=200,
        drop_temp_c=212,
        first_crack_sec=490,
        total_time_sec=660,
        roast_level="City",
        notes="berry",
    )
    roast = store.get_roast(conn, roast_id)
    assert round(float(roast["weight_loss_pct"]), 2) == 16.0
    assert roast["lot_name"] == "Ethiopia Guji"
    assert store.get_lot(conn, lot_id)["remaining_weight_g"] == 750.0
    listed = store.list_roasts(conn, lot_id)
    assert listed[0]["id"] == roast_id


def test_roast_rejects_oversized_batch_and_bad_weights(conn):
    lot_id = _lot(conn, weight=300)
    with pytest.raises(store.RoastLogError, match="only has 300.0 g"):
        store.add_roast(conn, lot_id=lot_id, charge_weight_g=400, drop_weight_g=340)
    with pytest.raises(store.RoastLogError, match="greater than zero"):
        store.add_roast(conn, lot_id=lot_id, charge_weight_g=250, drop_weight_g=0)
    with pytest.raises(store.RoastLogError, match="less than charge"):
        store.add_roast(conn, lot_id=lot_id, charge_weight_g=250, drop_weight_g=250)
    with pytest.raises(store.RoastLogError, match="after total roast time"):
        store.add_roast(
            conn,
            lot_id=lot_id,
            charge_weight_g=250,
            drop_weight_g=210,
            first_crack_sec=700,
            total_time_sec=600,
        )
    assert store.get_lot(conn, lot_id)["remaining_weight_g"] == 300.0


def test_profile_lifecycle_and_validation(conn):
    profile_id = store.add_profile(
        conn,
        name="City Medium",
        charge_temp_c=200,
        drying_end_sec=240,
        first_crack_sec=480,
        development_sec=90,
        drop_temp_c=212,
        notes="baseline",
    )
    profiles = store.list_profiles(conn)
    assert profiles[0]["id"] == profile_id
    assert profiles[0]["name"] == "City Medium"
    with pytest.raises(store.RoastLogError, match="already exists"):
        store.add_profile(conn, name="City Medium")
    with pytest.raises(store.RoastLogError, match="before drying end"):
        store.add_profile(conn, name="Bad Order", drying_end_sec=300, first_crack_sec=200)


def test_roast_can_reference_profile(conn):
    lot_id = _lot(conn)
    profile_id = store.add_profile(conn, name="Baseline")
    roast_id = store.add_roast(
        conn,
        lot_id=lot_id,
        charge_weight_g=250,
        drop_weight_g=212,
        profile_id=profile_id,
    )
    assert store.get_roast(conn, roast_id)["profile_name"] == "Baseline"
    with pytest.raises(store.RoastLogError, match="does not exist"):
        store.add_roast(
            conn,
            lot_id=lot_id,
            charge_weight_g=100,
            drop_weight_g=85,
            profile_id=999,
        )


def test_cupping_totals_and_validation(conn):
    lot_id = _lot(conn)
    roast_id = store.add_roast(
        conn, lot_id=lot_id, charge_weight_g=250, drop_weight_g=210
    )
    cupping_id = store.add_cupping(
        conn,
        roast_id=roast_id,
        aroma=8,
        flavor=8,
        acidity=7,
        body=7,
        sweetness=8,
        aftertaste=7,
        balance=7,
        overall=8,
        cupped_on="2026-02-03",
        notes="jasmine, lemon",
    )
    cuppings = store.list_cuppings(conn, roast_id)
    assert cuppings[0]["id"] == cupping_id
    assert cuppings[0]["total_score"] == 60
    assert store.get_cupping(conn, cupping_id)["notes"] == "jasmine, lemon"
    assert store.get_roast(conn, roast_id)["avg_cup_total"] == 60
    with pytest.raises(store.RoastLogError, match="cupping #999 does not exist"):
        store.get_cupping(conn, 999)
    with pytest.raises(store.RoastLogError, match="between 0 and 10"):
        store.add_cupping(
            conn,
            roast_id=roast_id,
            aroma=11,
            flavor=8,
            acidity=7,
            body=7,
            sweetness=8,
            aftertaste=7,
            balance=7,
            overall=8,
        )
