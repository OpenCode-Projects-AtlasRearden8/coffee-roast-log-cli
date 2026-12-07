from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import Any, Optional, Sequence

from . import __version__, db, store, summary
from .export import write_export
from .suggest import suggest_next_roast


def _table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    text_rows = [
        ["" if value is None else str(value) for value in row] for row in rows
    ]
    widths = [len(header) for header in headers]
    for row in text_rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))
    header_line = " | ".join(
        header.ljust(widths[index]) for index, header in enumerate(headers)
    )
    separator = "-+-".join("-" * width for width in widths)
    body = [
        " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in text_rows
    ]
    return "\n".join([header_line, separator, *body])


def _number(value: Any, digits: int = 1) -> str:
    if value is None:
        return ""
    return f"{float(value):.{digits}f}"


def _mmss(seconds: Any) -> str:
    if seconds is None:
        return ""
    total = int(seconds)
    return f"{total // 60}:{total % 60:02d}"


def _fmt_loss(value: Any) -> str:
    if value is None:
        return ""
    return f"{float(value):.1f}%"


def _print_lots(conn: sqlite3.Connection) -> None:
    lots = store.list_lots(conn)
    if not lots:
        print("No green-bean lots yet. Add one with 'lot add'.")
        return
    rows = [
        [
            lot["id"],
            lot["name"],
            lot["origin"],
            lot["process"],
            _number(lot["remaining_weight_g"]),
            _number(lot["initial_weight_g"]),
            lot["roast_count"],
        ]
        for lot in lots
    ]
    print(
        _table(
            ["ID", "Lot", "Origin", "Process", "Remaining g", "Initial g", "Roasts"],
            rows,
        )
    )


def _print_roasts(conn: sqlite3.Connection, lot_id: Optional[int] = None) -> None:
    roasts = store.list_roasts(conn, lot_id)
    if not roasts:
        print("No roasts yet. Add one with 'roast add'.")
        return
    rows = [
        [
            roast["id"],
            roast["roast_date"],
            roast["lot_name"],
            _number(roast["charge_weight_g"]),
            _number(roast["drop_weight_g"]),
            _fmt_loss(roast["weight_loss_pct"]),
            _mmss(roast["first_crack_sec"]),
            _mmss(roast["total_time_sec"]),
            _number(roast["avg_cup_total"]),
        ]
        for roast in roasts
    ]
    print(
        _table(
            [
                "ID",
                "Date",
                "Lot",
                "Charge g",
                "Drop g",
                "Loss",
                "First crack",
                "Total",
                "Cup /80",
            ],
            rows,
        )
    )


def _print_cuppings(conn: sqlite3.Connection, roast_id: Optional[int] = None) -> None:
    cuppings = store.list_cuppings(conn, roast_id)
    if not cuppings:
        print("No cuppings yet. Add one with 'cupping add'.")
        return
    rows = [
        [
            cupping["id"],
            cupping["roast_id"],
            cupping["cupped_on"],
            cupping["lot_name"],
            _number(cupping["total_score"]),
            cupping["notes"],
        ]
        for cupping in cuppings
    ]
    print(
        _table(["ID", "Roast", "Cupped", "Lot", "Total /80", "Notes"], rows)
    )


def _add_lot(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    lot_id = store.add_lot(
        conn,
        name=args.name,
        origin=args.origin,
        initial_weight_g=args.weight,
        process=args.process,
        varietal=args.varietal,
        harvest_year=args.harvest_year,
        purchase_date=args.purchase_date,
        notes=args.notes,
    )
    lot = store.get_lot(conn, lot_id)
    print(f"Added lot #{lot_id}: {lot['name']} ({_number(lot['remaining_weight_g'])} g)")


def _show_lot(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    lot = store.get_lot(conn, args.lot_id)
    print(f"Lot #{lot['id']}: {lot['name']}")
    print(f"Origin: {lot['origin']}")
    print(f"Process: {lot['process']}")
    if lot["varietal"]:
        print(f"Varietal: {lot['varietal']}")
    if lot["harvest_year"]:
        print(f"Harvest year: {lot['harvest_year']}")
    if lot["purchase_date"]:
        print(f"Purchased: {lot['purchase_date']}")
    print(f"Initial weight: {_number(lot['initial_weight_g'])} g")
    print(f"Remaining weight: {_number(lot['remaining_weight_g'])} g")
    if lot["notes"]:
        print(f"Notes: {lot['notes']}")
    roasts = store.list_roasts(conn, args.lot_id)
    print(f"Roasts logged: {len(roasts)}")


def _add_profile(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    profile_id = store.add_profile(
        conn,
        name=args.name,
        charge_temp_c=args.charge_temp,
        drying_end_sec=args.drying_end,
        first_crack_sec=args.first_crack,
        development_sec=args.development,
        drop_temp_c=args.drop_temp,
        notes=args.notes,
    )
    print(f"Added profile #{profile_id}: {args.name}")


def _print_profiles(conn: sqlite3.Connection) -> None:
    profiles = store.list_profiles(conn)
    if not profiles:
        print("No profiles yet. Add one with 'profile add'.")
        return
    rows = [
        [
            profile["id"],
            profile["name"],
            _number(profile["charge_temp_c"]),
            _mmss(profile["drying_end_sec"]),
            _mmss(profile["first_crack_sec"]),
            _mmss(profile["development_sec"]),
            _number(profile["drop_temp_c"]),
        ]
        for profile in profiles
    ]
    print(
        _table(
            ["ID", "Name", "Charge C", "Drying end", "First crack", "Development", "Drop C"],
            rows,
        )
    )


def _add_roast(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    roast_id = store.add_roast(
        conn,
        lot_id=args.lot,
        charge_weight_g=args.charge,
        drop_weight_g=args.drop,
        roast_date=args.date,
        profile_id=args.profile,
        charge_temp_c=args.charge_temp,
        drop_temp_c=args.drop_temp,
        first_crack_sec=args.first_crack,
        total_time_sec=args.total_time,
        roast_level=args.level,
        notes=args.notes,
    )
    roast = store.get_roast(conn, roast_id)
    lot = store.get_lot(conn, args.lot)
    print(f"Added roast #{roast_id}: {lot['name']} on {roast['roast_date']}")
    print(
        "Weight loss: {:.1f}% ({:.1f} g -> {:.1f} g)".format(
            float(roast["weight_loss_pct"]),
            float(roast["charge_weight_g"]),
            float(roast["drop_weight_g"]),
        )
    )
    if roast["first_crack_sec"] is not None or roast["total_time_sec"] is not None:
        print(
            f"First crack {_mmss(roast['first_crack_sec']) or 'n/a'}; "
            f"total {_mmss(roast['total_time_sec']) or 'n/a'}"
        )
    print(f"Green remaining for lot #{args.lot}: {_number(lot['remaining_weight_g'])} g")


def _show_roast(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    roast = store.get_roast(conn, args.roast_id)
    print(f"Roast #{roast['id']}: {roast['lot_name']} on {roast['roast_date']}")
    if roast["profile_name"]:
        print(f"Profile: {roast['profile_name']}")
    print(
        "Weight: {:.1f} g -> {:.1f} g ({:.1f}% loss)".format(
            float(roast["charge_weight_g"]),
            float(roast["drop_weight_g"]),
            float(roast["weight_loss_pct"]),
        )
    )
    if roast["charge_temp_c"] is not None:
        print(f"Charge temperature: {_number(roast['charge_temp_c'])} C")
    if roast["drop_temp_c"] is not None:
        print(f"Drop temperature: {_number(roast['drop_temp_c'])} C")
    if roast["first_crack_sec"] is not None:
        print(f"First crack: {_mmss(roast['first_crack_sec'])}")
    if roast["total_time_sec"] is not None:
        print(f"Total time: {_mmss(roast['total_time_sec'])}")
    if roast["roast_level"]:
        print(f"Roast level: {roast['roast_level']}")
    if roast["notes"]:
        print(f"Notes: {roast['notes']}")
    cuppings = store.list_cuppings(conn, args.roast_id)
    if cuppings:
        print("Cuppings:")
        for cupping in cuppings:
            print(
                f"- #{cupping['id']} on {cupping['cupped_on']}: "
                f"{float(cupping['total_score']):.1f}/80"
            )
            if cupping["notes"]:
                print(f"  {cupping['notes']}")
    else:
        print("Cuppings: none")


def _add_cupping(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    cupping_id = store.add_cupping(
        conn,
        roast_id=args.roast,
        aroma=args.aroma,
        flavor=args.flavor,
        acidity=args.acidity,
        body=args.body,
        sweetness=args.sweetness,
        aftertaste=args.aftertaste,
        balance=args.balance,
        overall=args.overall,
        cupped_on=args.cupped_on,
        notes=args.notes,
    )
    cupping = next(
        item for item in store.list_cuppings(conn, args.roast) if item["id"] == cupping_id
    )
    print(
        f"Added cupping #{cupping_id} for roast #{args.roast}: "
        f"{float(cupping['total_score']):.1f}/80"
    )


def _show_cupping(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    cupping = store.get_cupping(conn, args.cupping_id)
    print(
        f"Cupping #{cupping['id']}: roast #{cupping['roast_id']} "
        f"({cupping['lot_name']}) on {cupping['cupped_on']}"
    )
    for field in (
        "aroma",
        "flavor",
        "acidity",
        "body",
        "sweetness",
        "aftertaste",
        "balance",
        "overall",
    ):
        print(f"{field.capitalize()}: {float(cupping[field]):.1f}/10")
    print(f"Total: {float(cupping['total_score']):.1f}/80")
    if cupping["notes"]:
        print(f"Notes: {cupping['notes']}")


def _print_suggestion(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    suggestion = suggest_next_roast(conn, args.lot)
    roast_word = "roast" if suggestion["sample_size"] == 1 else "roasts"
    print(
        f"Next-roast suggestions for {suggestion['scope']} "
        f"({suggestion['sample_size']} {roast_word}, {suggestion['cupped_sample_size']} cupped)"
    )
    if suggestion["avg_weight_loss_pct"] is not None:
        print(
            "Average weight loss: {:.1f}% (range {:.1f}-{:.1f}%)".format(
                float(suggestion["avg_weight_loss_pct"]),
                float(suggestion["min_weight_loss_pct"]),
                float(suggestion["max_weight_loss_pct"]),
            )
        )
    if suggestion["avg_cup_total"] is not None:
        print(f"Average cupping: {float(suggestion['avg_cup_total']):.1f}/80")
    print(f"Confidence: {suggestion['confidence']}")
    for item in suggestion["recommendations"]:
        print(f"- {item}")


def _summarize(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    local = summary.build_local_summary(conn, args.lot)
    if not args.llm:
        print(local["text"])
        return

    settings = summary.llm_settings()
    endpoint = args.endpoint or settings["endpoint"]
    model = args.model or settings["model"]
    try:
        text = summary.summarize_with_llm(
            local["text"],
            endpoint=endpoint,
            model=model,
            api_key=settings["api_key"],
            timeout=args.timeout,
        )
    except summary.LlmError as exc:
        print(f"warning: {exc}; showing local summary instead", file=sys.stderr)
        print(local["text"])
        return
    print(f"AI-assisted summary ({model})")
    print(text)


def _export(conn: sqlite3.Connection, args: argparse.Namespace) -> None:
    destination = args.out
    if destination is None:
        destination = "-"
    result = write_export(conn, args.format, destination)
    if destination == "-":
        print(result, end="")
    else:
        print(f"Wrote {args.format} export to {result}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="coffee-roast",
        description=(
            "Local-first roast log for home coffee roasters: green lots, profiles, "
            "roasts, weight loss, cupping scores, suggestions, and exports."
        ),
    )
    parser.add_argument(
        "--db",
        default=db.default_db_path(),
        help="SQLite database path (default: roastlog.db; env: COFFEE_ROAST_DB)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="create the local SQLite database")

    lot = subparsers.add_parser("lot", help="manage green-bean lots")
    lot_sub = lot.add_subparsers(dest="lot_command", required=True)
    lot_add = lot_sub.add_parser("add", help="add a green-bean lot")
    lot_add.add_argument("--name", required=True)
    lot_add.add_argument("--origin", required=True)
    lot_add.add_argument("--weight", type=float, required=True, help="initial grams")
    lot_add.add_argument("--process", default="unknown")
    lot_add.add_argument("--varietal", default="")
    lot_add.add_argument("--harvest-year", type=int)
    lot_add.add_argument("--purchase-date")
    lot_add.add_argument("--notes", default="")
    lot_sub.add_parser("list", help="list green-bean lots")
    lot_show = lot_sub.add_parser("show", help="show one green-bean lot")
    lot_show.add_argument("lot_id", type=int)
    lot_adjust = lot_sub.add_parser("adjust", help="set remaining green weight")
    lot_adjust.add_argument("lot_id", type=int)
    lot_adjust.add_argument("--remaining", type=float, required=True)

    profile = subparsers.add_parser("profile", help="manage roast profiles")
    profile_sub = profile.add_subparsers(dest="profile_command", required=True)
    profile_add = profile_sub.add_parser("add", help="add a roast profile")
    profile_add.add_argument("--name", required=True)
    profile_add.add_argument("--charge-temp", type=float)
    profile_add.add_argument("--drying-end", type=int, help="seconds")
    profile_add.add_argument("--first-crack", type=int, help="seconds")
    profile_add.add_argument("--development", type=int, help="seconds")
    profile_add.add_argument("--drop-temp", type=float)
    profile_add.add_argument("--notes", default="")
    profile_sub.add_parser("list", help="list roast profiles")

    roast = subparsers.add_parser("roast", help="manage roast batches")
    roast_sub = roast.add_subparsers(dest="roast_command", required=True)
    roast_add = roast_sub.add_parser("add", help="add a roast batch")
    roast_add.add_argument("--lot", type=int, required=True)
    roast_add.add_argument("--charge", type=float, required=True, help="grams")
    roast_add.add_argument("--drop", type=float, required=True, help="grams")
    roast_add.add_argument("--date", help="YYYY-MM-DD; default today")
    roast_add.add_argument("--profile", type=int)
    roast_add.add_argument("--charge-temp", type=float, help="C")
    roast_add.add_argument("--drop-temp", type=float, help="C")
    roast_add.add_argument("--first-crack", type=int, help="seconds")
    roast_add.add_argument("--total-time", type=int, help="seconds")
    roast_add.add_argument("--level", default="", help="e.g. City, Full City")
    roast_add.add_argument("--notes", default="")
    roast_list = roast_sub.add_parser("list", help="list roast batches")
    roast_list.add_argument("--lot", type=int)
    roast_show = roast_sub.add_parser("show", help="show one roast and its cuppings")
    roast_show.add_argument("roast_id", type=int)

    cupping = subparsers.add_parser("cupping", help="manage cupping scores")
    cupping_sub = cupping.add_subparsers(dest="cupping_command", required=True)
    cupping_add = cupping_sub.add_parser("add", help="add a cupping score")
    cupping_add.add_argument("--roast", type=int, required=True)
    for field in (
        "aroma",
        "flavor",
        "acidity",
        "body",
        "sweetness",
        "aftertaste",
        "balance",
        "overall",
    ):
        cupping_add.add_argument(f"--{field}", type=float, required=True, help="0-10")
    cupping_add.add_argument("--cupped-on", help="YYYY-MM-DD; default today")
    cupping_add.add_argument("--notes", default="")
    cupping_list = cupping_sub.add_parser("list", help="list cupping scores")
    cupping_list.add_argument("--roast", type=int)
    cupping_show = cupping_sub.add_parser("show", help="show one cupping score")
    cupping_show.add_argument("cupping_id", type=int)

    suggest = subparsers.add_parser(
        "suggest", help="suggest next-roast adjustments from prior batches"
    )
    suggest.add_argument("--lot", type=int)

    export = subparsers.add_parser("export", help="export CSV or Markdown logs")
    export.add_argument("--format", choices=("csv", "markdown"), default="csv")
    export.add_argument("--out", help="output path; default - for stdout")

    summarize = subparsers.add_parser(
        "summarize", help="summarize tasting notes and roast trends"
    )
    summarize.add_argument("--lot", type=int)
    summarize.add_argument(
        "--llm",
        action="store_true",
        help="use an OpenAI-compatible endpoint (default local Ollama)",
    )
    summarize.add_argument("--endpoint", help="override LLM chat completions URL")
    summarize.add_argument("--model", help="override LLM model name")
    summarize.add_argument("--timeout", type=float, default=30.0, help="seconds")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        conn = db.open_db(args.db)
    except (sqlite3.Error, OSError) as exc:
        print(f"error: could not open database: {exc}", file=sys.stderr)
        return 2

    try:
        if args.command == "init":
            print(f"Initialized roast log at {Path(args.db).resolve()}")
        elif args.command == "lot":
            if args.lot_command == "add":
                _add_lot(conn, args)
            elif args.lot_command == "list":
                _print_lots(conn)
            elif args.lot_command == "show":
                _show_lot(conn, args)
            elif args.lot_command == "adjust":
                store.adjust_lot(conn, args.lot_id, args.remaining)
                lot = store.get_lot(conn, args.lot_id)
                print(
                    f"Lot #{args.lot_id} remaining weight set to "
                    f"{_number(lot['remaining_weight_g'])} g"
                )
        elif args.command == "profile":
            if args.profile_command == "add":
                _add_profile(conn, args)
            elif args.profile_command == "list":
                _print_profiles(conn)
        elif args.command == "roast":
            if args.roast_command == "add":
                _add_roast(conn, args)
            elif args.roast_command == "list":
                _print_roasts(conn, args.lot)
            elif args.roast_command == "show":
                _show_roast(conn, args)
        elif args.command == "cupping":
            if args.cupping_command == "add":
                _add_cupping(conn, args)
            elif args.cupping_command == "list":
                _print_cuppings(conn, args.roast)
            elif args.cupping_command == "show":
                _show_cupping(conn, args)
        elif args.command == "suggest":
            _print_suggestion(conn, args)
        elif args.command == "export":
            _export(conn, args)
        elif args.command == "summarize":
            _summarize(conn, args)
    except (store.RoastLogError, sqlite3.Error, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()
    return 0
