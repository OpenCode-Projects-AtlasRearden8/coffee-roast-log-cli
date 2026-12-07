import pytest

from coffeeroast import db


@pytest.fixture
def conn(tmp_path):
    connection = db.open_db(tmp_path / "roastlog.db")
    yield connection
    connection.close()


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "roastlog.db")
