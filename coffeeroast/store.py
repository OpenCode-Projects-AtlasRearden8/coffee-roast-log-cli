from __future__ import annotations

import math
import sqlite3
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

CUPPING_TOTAL_SQL = (
    "(c.aroma + c.flavor + c.acidity + c.body + c.sweetness + "
    "c.aftertaste + c.balance + c.overall)"
)


class RoastLogError(Exception):
    """Raised when a roast-log operation cannot be completed."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _text(value: Optional[str], field: str, required: bool = False) -> str:
    cleaned = (value or "").strip()
    if required and not cleaned:
        raise RoastLogError(f"{field} is required")
    return cleaned


def _positive_number(value: float, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise RoastLogError(f"{field} must be a number") from None
    if not math.isfinite(number) or number <= 0:
        raise RoastLogError(f"{field} must be greater than zero")
    return number


def _non_negative_number(value: Optional[float], field: str) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise RoastLogError(f"{field} must be a number") from None
    if not math.isfinite(number) or number < 0:
        raise RoastLogError(f"{field} cannot be negative")
    return number


def _non_negative_int(value: Optional[int], field: str) -> Optional[int]:
    if value is None:
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise RoastLogError(f"{field} must be a whole number") from None
    if number < 0:
        raise RoastLogError(f"{field} cannot be negative")
    return number


def _iso_date(value: Optional[str], field: str) -> str:
    if value is None or not str(value).strip():
        return date.today().isoformat()
    cleaned = str(value).strip()
    try:
        date.fromisoformat(cleaned)
    except ValueError:
        raise RoastLogError(f"{field} must use YYYY-MM-DD") from None
    return cleaned


def _score(value: float, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise RoastLogError(f"{field} must be a number") from None
    if not math.isfinite(number) or number < 0 or number > 10:
        raise RoastLogError(f"{field} must be between 0 and 10")
    return number


def _row(row: sqlite3.Row) -> Dict[str, Any]:
    return dict(row)


def add_lot(
    conn: sqlite3.Connection,
    name: str,
    origin: str,
    initial_weight_g: float,
    process: str = "unknown",
    varietal: str = "",
    harvest_year: Optional[int] = None,
    purchase_date: Optional[str] = None,
    notes: str = "",
) -> int:
    name = _text(name, "lot name", required=True)
    origin = _text(origin, "origin", required=True)
    process = _text(process, "process") or "unknown"
    weight = _positive_number(initial_weight_g, "initial weight")
    current_year = date.today().year
    if harvest_year is not None:
        try:
            harvest_year = int(harvest_year)
        except (TypeError, ValueError):
            raise RoastLogError("harvest year must be a whole number") from None
        if harvest_year < 1900 or harvest_year > current_year + 1:
            raise RoastLogError("harvest year is outside a plausible range")
    if purchase_date is not None and str(purchase_date).strip():
        purchase_date = _iso_date(purchase_date, "purchase date")
    else:
        purchase_date = None

    with conn:
        cursor = conn.execute(
            """
            INSERT INTO green_lots
                (name, origin, process, varietal, harvest_year, purchase_date,
                 initial_weight_g, remaining_weight_g, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                origin,
                process,
                _text(varietal, "varietal"),
                harvest_year,
                purchase_date,
                weight,
                weight,
                _text(notes, "notes"),
                utc_now(),
            ),
        )
    return int(cursor.lastrowid)


def list_lots(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT l.*,
               COUNT(r.id) AS roast_count,
               COALESCE(SUM(r.charge_weight_g), 0) AS green_used_g
        FROM green_lots l
        LEFT JOIN roasts r ON r.lot_id = l.id
        GROUP BY l.id
        ORDER BY l.id
        """
    ).fetchall()
    return [_row(row) for row in rows]


def get_lot(conn: sqlite3.Connection, lot_id: int) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM green_lots WHERE id = ?", (lot_id,)).fetchone()
    if row is None:
        raise RoastLogError(f"lot #{lot_id} does not exist")
    return _row(row)


def adjust_lot(conn: sqlite3.Connection, lot_id: int, remaining_weight_g: float) -> None:
    get_lot(conn, lot_id)
    remaining = _non_negative_number(remaining_weight_g, "remaining weight")
    with conn:
        conn.execute(
            "UPDATE green_lots SET remaining_weight_g = ? WHERE id = ?",
            (remaining, lot_id),
        )


def add_profile(
    conn: sqlite3.Connection,
    name: str,
    charge_temp_c: Optional[float] = None,
    drying_end_sec: Optional[int] = None,
    first_crack_sec: Optional[int] = None,
    development_sec: Optional[int] = None,
    drop_temp_c: Optional[float] = None,
    notes: str = "",
) -> int:
    name = _text(name, "profile name", required=True)
    values = (
        _non_negative_number(charge_temp_c, "charge temperature"),
        _non_negative_int(drying_end_sec, "drying end time"),
        _non_negative_int(first_crack_sec, "first crack time"),
        _non_negative_int(development_sec, "development time"),
        _non_negative_number(drop_temp_c, "drop temperature"),
    )
    if values[2] is not None and values[1] is not None and values[2] < values[1]:
        raise RoastLogError("first crack time cannot be before drying end time")
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO profiles
                    (name, charge_temp_c, drying_end_sec, first_crack_sec,
                     development_sec, drop_temp_c, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, *values, _text(notes, "notes"), utc_now()),
            )
    except sqlite3.IntegrityError:
        raise RoastLogError(f"profile name '{name}' already exists") from None
    return int(cursor.lastrowid)


def list_profiles(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM profiles ORDER BY id").fetchall()
    return [_row(row) for row in rows]


def add_roast(
    conn: sqlite3.Connection,
    lot_id: int,
    charge_weight_g: float,
    drop_weight_g: float,
    roast_date: Optional[str] = None,
    profile_id: Optional[int] = None,
    charge_temp_c: Optional[float] = None,
    drop_temp_c: Optional[float] = None,
    first_crack_sec: Optional[int] = None,
    total_time_sec: Optional[int] = None,
    roast_level: str = "",
    notes: str = "",
) -> int:
    lot = get_lot(conn, lot_id)
    charge = _positive_number(charge_weight_g, "charge weight")
    drop = _positive_number(drop_weight_g, "drop weight")
    if drop >= charge:
        raise RoastLogError("drop weight must be less than charge weight")
    if charge > float(lot["remaining_weight_g"]) + 1e-9:
        raise RoastLogError(
            f"lot #{lot_id} only has {float(lot['remaining_weight_g']):.1f} g remaining"
        )
    roast_date = _iso_date(roast_date, "roast date")
    if profile_id is not None:
        existing = conn.execute(
            "SELECT id FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        if existing is None:
            raise RoastLogError(f"profile #{profile_id} does not exist")
    crack = _non_negative_int(first_crack_sec, "first crack time")
    total = _non_negative_int(total_time_sec, "total time")
    if crack is not None and total is not None and crack > total:
        raise RoastLogError("first crack time cannot be after total roast time")

    with conn:
        cursor = conn.execute(
            """
            INSERT INTO roasts
                (lot_id, profile_id, roast_date, charge_weight_g, drop_weight_g,
                 charge_temp_c, drop_temp_c, first_crack_sec, total_time_sec,
                 roast_level, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lot_id,
                profile_id,
                roast_date,
                charge,
                drop,
                _non_negative_number(charge_temp_c, "charge temperature"),
                _non_negative_number(drop_temp_c, "drop temperature"),
                crack,
                total,
                _text(roast_level, "roast level"),
                _text(notes, "notes"),
                utc_now(),
            ),
        )
        conn.execute(
            "UPDATE green_lots SET remaining_weight_g = remaining_weight_g - ? WHERE id = ?",
            (charge, lot_id),
        )
    return int(cursor.lastrowid)


def list_roasts(
    conn: sqlite3.Connection, lot_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    query = f"""
        SELECT r.*,
               l.name AS lot_name,
               l.origin AS lot_origin,
               l.process AS lot_process,
               p.name AS profile_name,
               p.charge_temp_c AS profile_charge_temp_c,
               p.first_crack_sec AS profile_first_crack_sec,
               p.development_sec AS profile_development_sec,
               (r.charge_weight_g - r.drop_weight_g) * 100.0 / r.charge_weight_g
                   AS weight_loss_pct,
               (SELECT AVG({CUPPING_TOTAL_SQL})
                  FROM cuppings c WHERE c.roast_id = r.id) AS avg_cup_total,
               (SELECT COUNT(*) FROM cuppings c WHERE c.roast_id = r.id)
                   AS cupping_count
        FROM roasts r
        JOIN green_lots l ON l.id = r.lot_id
        LEFT JOIN profiles p ON p.id = r.profile_id
    """
    params: List[Any] = []
    if lot_id is not None:
        get_lot(conn, lot_id)
        query += " WHERE r.lot_id = ?"
        params.append(lot_id)
    query += " ORDER BY r.roast_date, r.id"
    return [_row(row) for row in conn.execute(query, params).fetchall()]


def get_roast(conn: sqlite3.Connection, roast_id: int) -> Dict[str, Any]:
    matches = [r for r in list_roasts(conn) if int(r["id"]) == int(roast_id)]
    if not matches:
        raise RoastLogError(f"roast #{roast_id} does not exist")
    return matches[0]


def add_cupping(
    conn: sqlite3.Connection,
    roast_id: int,
    aroma: float,
    flavor: float,
    acidity: float,
    body: float,
    sweetness: float,
    aftertaste: float,
    balance: float,
    overall: float,
    cupped_on: Optional[str] = None,
    notes: str = "",
) -> int:
    get_roast(conn, roast_id)
    values = [
        _score(value, field)
        for value, field in (
            (aroma, "aroma"),
            (flavor, "flavor"),
            (acidity, "acidity"),
            (body, "body"),
            (sweetness, "sweetness"),
            (aftertaste, "aftertaste"),
            (balance, "balance"),
            (overall, "overall"),
        )
    ]
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO cuppings
                (roast_id, cupped_on, aroma, flavor, acidity, body, sweetness,
                 aftertaste, balance, overall, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                roast_id,
                _iso_date(cupped_on, "cupping date"),
                *values,
                _text(notes, "notes"),
                utc_now(),
            ),
        )
    return int(cursor.lastrowid)


def list_cuppings(
    conn: sqlite3.Connection, roast_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    query = f"""
        SELECT c.*, {CUPPING_TOTAL_SQL} AS total_score,
               r.roast_date, l.name AS lot_name
        FROM cuppings c
        JOIN roasts r ON r.id = c.roast_id
        JOIN green_lots l ON l.id = r.lot_id
    """
    params: List[Any] = []
    if roast_id is not None:
        get_roast(conn, roast_id)
        query += " WHERE c.roast_id = ?"
        params.append(roast_id)
    query += " ORDER BY c.cupped_on, c.id"
    return [_row(row) for row in conn.execute(query, params).fetchall()]


def get_cupping(conn: sqlite3.Connection, cupping_id: int) -> Dict[str, Any]:
    matches = [
        cupping
        for cupping in list_cuppings(conn)
        if int(cupping["id"]) == int(cupping_id)
    ]
    if not matches:
        raise RoastLogError(f"cupping #{cupping_id} does not exist")
    return matches[0]
