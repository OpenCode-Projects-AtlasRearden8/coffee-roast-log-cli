from coffeeroast import db


def test_open_db_creates_expected_tables(tmp_path):
    conn = db.open_db(tmp_path / "fresh.db")
    names = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    assert {"green_lots", "profiles", "roasts", "cuppings"} <= names
    conn.close()


def test_init_db_is_idempotent(tmp_path):
    path = tmp_path / "repeat.db"
    first = db.open_db(path)
    first.close()
    second = db.open_db(path)
    assert second.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    second.close()
