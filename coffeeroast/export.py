from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date
from typing import Any, List, Union

from pathlib import Path

from . import store
from .suggest import suggest_next_roast

CSV_COLUMNS = [
    "roast_id",
    "roast_date",
    "lot",
    "origin",
    "process",
    "profile",
    "charge_weight_g",
    "drop_weight_g",
    "weight_loss_pct",
    "charge_temp_c",
    "drop_temp_c",
    "first_crack_sec",
    "total_time_sec",
    "roast_level",
    "avg_cup_total",
    "cupping_count",
    "notes",
]


def _number(value: Any, digits: int = 2) -> str:
    if value is None:
        return ""
    return f"{float(value):.{digits}f}"


def _mmss(seconds: Any) -> str:
    if seconds is None:
        return ""
    total = int(seconds)
    return f"{total // 60}:{total % 60:02d}"


def build_csv(conn: sqlite3.Connection) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for roast in store.list_roasts(conn):
        writer.writerow(
            {
                "roast_id": roast["id"],
                "roast_date": roast["roast_date"],
                "lot": roast["lot_name"],
                "origin": roast["lot_origin"],
                "process": roast["lot_process"],
                "profile": roast["profile_name"] or "",
                "charge_weight_g": _number(roast["charge_weight_g"], 1),
                "drop_weight_g": _number(roast["drop_weight_g"], 1),
                "weight_loss_pct": _number(roast["weight_loss_pct"]),
                "charge_temp_c": _number(roast["charge_temp_c"], 1),
                "drop_temp_c": _number(roast["drop_temp_c"], 1),
                "first_crack_sec": roast["first_crack_sec"] or "",
                "total_time_sec": roast["total_time_sec"] or "",
                "roast_level": roast["roast_level"],
                "avg_cup_total": _number(roast["avg_cup_total"]),
                "cupping_count": roast["cupping_count"],
                "notes": roast["notes"],
            }
        )
    return buffer.getvalue()


def _md(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _table(headers: List[str], rows: List[List[Any]]) -> List[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_md(cell) for cell in row) + " |")
    return lines


def build_markdown(conn: sqlite3.Connection) -> str:
    lots = store.list_lots(conn)
    profiles = store.list_profiles(conn)
    roasts = store.list_roasts(conn)
    cuppings = store.list_cuppings(conn)

    lines: List[str] = [
        "# Coffee Roast Log",
        "",
        f"Generated locally on {date.today().isoformat()} by coffee-roast-log.",
        "",
        "## Green-bean inventory",
        "",
    ]
    if lots:
        lines.extend(
            _table(
                [
                    "ID",
                    "Lot",
                    "Origin",
                    "Process",
                    "Initial g",
                    "Remaining g",
                    "Green used g",
                    "Batches",
                ],
                [
                    [
                        lot["id"],
                        lot["name"],
                        lot["origin"],
                        lot["process"],
                        _number(lot["initial_weight_g"], 1),
                        _number(lot["remaining_weight_g"], 1),
                        _number(lot["green_used_g"], 1),
                        lot["roast_count"],
                    ]
                    for lot in lots
                ],
            )
        )
    else:
        lines.append("No green-bean lots logged yet.")

    lines.extend(["", "## Profiles", ""])
    if profiles:
        lines.extend(
            _table(
                [
                    "ID",
                    "Name",
                    "Charge C",
                    "Drying end",
                    "First crack",
                    "Development",
                    "Drop C",
                    "Notes",
                ],
                [
                    [
                        profile["id"],
                        profile["name"],
                        _number(profile["charge_temp_c"], 1),
                        _mmss(profile["drying_end_sec"]),
                        _mmss(profile["first_crack_sec"]),
                        _mmss(profile["development_sec"]),
                        _number(profile["drop_temp_c"], 1),
                        profile["notes"],
                    ]
                    for profile in profiles
                ],
            )
        )
    else:
        lines.append("No profiles logged yet.")

    lines.extend(["", "## Roast log", ""])
    if roasts:
        lines.extend(
            _table(
                [
                    "ID",
                    "Date",
                    "Lot",
                    "Profile",
                    "Charge g",
                    "Drop g",
                    "Loss %",
                    "Charge C",
                    "Drop C",
                    "First crack",
                    "Total",
                    "Level",
                    "Cup /80",
                    "Notes",
                ],
                [
                    [
                        roast["id"],
                        roast["roast_date"],
                        roast["lot_name"],
                        roast["profile_name"] or "",
                        _number(roast["charge_weight_g"], 1),
                        _number(roast["drop_weight_g"], 1),
                        _number(roast["weight_loss_pct"]),
                        _number(roast["charge_temp_c"], 1),
                        _number(roast["drop_temp_c"], 1),
                        _mmss(roast["first_crack_sec"]),
                        _mmss(roast["total_time_sec"]),
                        roast["roast_level"],
                        _number(roast["avg_cup_total"]),
                        roast["notes"],
                    ]
                    for roast in roasts
                ],
            )
        )
    else:
        lines.append("No roasts logged yet.")

    lines.extend(["", "## Cupping scores", ""])
    if cuppings:
        lines.extend(
            _table(
                [
                    "ID",
                    "Roast",
                    "Lot",
                    "Cupped",
                    "Aroma",
                    "Flavor",
                    "Acidity",
                    "Body",
                    "Sweet",
                    "Aftertaste",
                    "Balance",
                    "Overall",
                    "Total /80",
                    "Notes",
                ],
                [
                    [
                        cupping["id"],
                        cupping["roast_id"],
                        cupping["lot_name"],
                        cupping["cupped_on"],
                        _number(cupping["aroma"], 1),
                        _number(cupping["flavor"], 1),
                        _number(cupping["acidity"], 1),
                        _number(cupping["body"], 1),
                        _number(cupping["sweetness"], 1),
                        _number(cupping["aftertaste"], 1),
                        _number(cupping["balance"], 1),
                        _number(cupping["overall"], 1),
                        _number(cupping["total_score"], 1),
                        cupping["notes"],
                    ]
                    for cupping in cuppings
                ],
            )
        )
    else:
        lines.append("No cupping scores logged yet.")

    lines.extend(["", "## Next-roast suggestions", ""])
    suggestion_count = 0
    for lot in lots:
        if int(lot["roast_count"]) == 0:
            continue
        suggestion = suggest_next_roast(conn, int(lot["id"]))
        suggestion_count += 1
        lines.append(f"### {lot['name']}")
        lines.append("")
        lines.append(
            "Confidence: {}. {}".format(
                suggestion["confidence"],
                suggestion["trend"].capitalize() + ".",
            )
        )
        lines.append("")
        lines.extend(f"- {item}" for item in suggestion["recommendations"])
        lines.append("")
    if suggestion_count == 0:
        lines.append("No roast history available for suggestions yet.")

    return "\n".join(lines).rstrip() + "\n"


def write_export(
    conn: sqlite3.Connection, export_format: str, destination: Union[str, Path]
) -> str:
    if export_format == "csv":
        content = build_csv(conn)
    elif export_format == "markdown":
        content = build_markdown(conn)
    else:
        raise store.RoastLogError("format must be 'csv' or 'markdown'")
    text = content
    path = str(destination)
    if path == "-":
        return text
    Path(path).write_text(text, encoding="utf-8")
    return path
