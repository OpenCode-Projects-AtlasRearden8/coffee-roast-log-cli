from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Union

DEFAULT_DB = "roastlog.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS green_lots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    origin TEXT NOT NULL,
    process TEXT NOT NULL DEFAULT 'unknown',
    varietal TEXT NOT NULL DEFAULT '',
    harvest_year INTEGER,
    purchase_date TEXT,
    initial_weight_g REAL NOT NULL CHECK (initial_weight_g > 0),
    remaining_weight_g REAL NOT NULL CHECK (remaining_weight_g >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    charge_temp_c REAL,
    drying_end_sec INTEGER,
    first_crack_sec INTEGER,
    development_sec INTEGER,
    drop_temp_c REAL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS roasts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL REFERENCES green_lots(id),
    profile_id INTEGER REFERENCES profiles(id),
    roast_date TEXT NOT NULL,
    charge_weight_g REAL NOT NULL CHECK (charge_weight_g > 0),
    drop_weight_g REAL NOT NULL CHECK (drop_weight_g >= 0),
    charge_temp_c REAL,
    drop_temp_c REAL,
    first_crack_sec INTEGER,
    total_time_sec INTEGER,
    roast_level TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cuppings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    roast_id INTEGER NOT NULL REFERENCES roasts(id) ON DELETE CASCADE,
    cupped_on TEXT NOT NULL,
    aroma REAL NOT NULL CHECK (aroma >= 0 AND aroma <= 10),
    flavor REAL NOT NULL CHECK (flavor >= 0 AND flavor <= 10),
    acidity REAL NOT NULL CHECK (acidity >= 0 AND acidity <= 10),
    body REAL NOT NULL CHECK (body >= 0 AND body <= 10),
    sweetness REAL NOT NULL CHECK (sweetness >= 0 AND sweetness <= 10),
    aftertaste REAL NOT NULL CHECK (aftertaste >= 0 AND aftertaste <= 10),
    balance REAL NOT NULL CHECK (balance >= 0 AND balance <= 10),
    overall REAL NOT NULL CHECK (overall >= 0 AND overall <= 10),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_roasts_lot ON roasts(lot_id);
CREATE INDEX IF NOT EXISTS idx_roasts_date ON roasts(roast_date);
CREATE INDEX IF NOT EXISTS idx_cuppings_roast ON cuppings(roast_id);
"""


def default_db_path() -> str:
    return os.environ.get("COFFEE_ROAST_DB", DEFAULT_DB)


def connect(db_path: Union[str, Path] = DEFAULT_DB) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def open_db(db_path: Union[str, Path] = DEFAULT_DB) -> sqlite3.Connection:
    conn = connect(db_path)
    init_schema(conn)
    return conn


def init_db(db_path: Union[str, Path] = DEFAULT_DB) -> sqlite3.Connection:
    return open_db(db_path)
