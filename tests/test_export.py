import csv
import io

from coffeeroast import store
from coffeeroast.export import build_csv, build_markdown, write_export


def _seed(conn):
    lot_id = store.add_lot(
        conn,
        name="Ethiopia Guji",
        origin="Ethiopia",
        initial_weight_g=1000,
        process="washed",
    )
    profile_id = store.add_profile(
        conn,
        name="City Medium",
        charge_temp_c=200,
        first_crack_sec=480,
        development_sec=90,
        drop_temp_c=212,
    )
    roast_id = store.add_roast(
        conn,
        lot_id=lot_id,
        profile_id=profile_id,
        charge_weight_g=250,
        drop_weight_g=210,
        roast_date="2026-02-01",
        charge_temp_c=200,
        drop_temp_c=212,
        first_crack_sec=490,
        total_time_sec=660,
        roast_level="City",
        notes="berry, citrus",
    )
    store.add_cupping(
        conn,
        roast_id=roast_id,
        aroma=8,
        flavor=8,
        acidity=8,
        body=8,
        sweetness=8,
        aftertaste=8,
        balance=8,
        overall=8,
        cupped_on="2026-02-03",
        notes="jasmine | lemon",
    )
    return lot_id, profile_id, roast_id


def test_build_csv_contains_roast_and_cupping_values(conn):
    _seed(conn)
    rows = list(csv.DictReader(io.StringIO(build_csv(conn))))
    assert len(rows) == 1
    row = rows[0]
    assert row["roast_id"] == "1"
    assert row["lot"] == "Ethiopia Guji"
    assert row["profile"] == "City Medium"
    assert row["weight_loss_pct"] == "16.00"
    assert row["avg_cup_total"] == "64.00"
    assert row["cupping_count"] == "1"
    assert row["notes"] == "berry, citrus"


def test_build_csv_handles_empty_log(conn):
    rows = list(csv.DictReader(io.StringIO(build_csv(conn))))
    assert rows == []


def test_build_markdown_has_sections_and_suggestions(conn):
    _seed(conn)
    text = build_markdown(conn)
    assert "# Coffee Roast Log" in text
    assert "## Green-bean inventory" in text
    assert "Green used g" in text
    assert "Roasted g" not in text
    assert "## Profiles" in text
    assert "## Roast log" in text
    assert "## Cupping scores" in text
    assert "## Next-roast suggestions" in text
    assert "Ethiopia Guji" in text
    assert "City Medium" in text
    assert "berry, citrus" in text
    assert "jasmine \\| lemon" in text
    assert "Confidence: low" in text


def test_write_export_file_and_stdout(conn, tmp_path):
    _seed(conn)
    target = tmp_path / "report.md"
    returned = write_export(conn, "markdown", target)
    assert returned == str(target)
    assert "# Coffee Roast Log" in target.read_text(encoding="utf-8")
    stdout_text = write_export(conn, "csv", "-")
    assert stdout_text.startswith("roast_id,roast_date,lot")


def test_write_export_rejects_unknown_format(conn):
    import pytest

    with pytest.raises(store.RoastLogError, match="format must be"):
        write_export(conn, "json", "-")
