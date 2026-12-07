from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional

from . import store

TARGET_LOSS_LOW = 13.0
TARGET_LOSS_HIGH = 18.0
TARGET_DEVELOPMENT_LOW = 18.0
TARGET_DEVELOPMENT_HIGH = 25.0


def _average(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return sum(values) / len(values)


def _plural(count: int, singular: str, plural: Optional[str] = None) -> str:
    if count == 1:
        return singular
    return plural or f"{singular}s"


def _confidence(cupped: int) -> str:
    if cupped >= 3:
        return "high"
    if cupped >= 2:
        return "medium"
    return "low"


def _trend(cupped_roasts: List[Dict[str, Any]]) -> str:
    if len(cupped_roasts) < 4:
        return "not enough cupped roasts to establish a trend"
    ordered = sorted(
        cupped_roasts, key=lambda roast: (roast["roast_date"], roast["id"])
    )
    midpoint = len(ordered) // 2
    early = _average([float(r["avg_cup_total"]) for r in ordered[:midpoint]])
    late = _average([float(r["avg_cup_total"]) for r in ordered[midpoint:]])
    delta = float(late) - float(early)
    if delta >= 3.0:
        return f"cupping scores are trending up by {delta:+.1f} points"
    if delta <= -3.0:
        return f"cupping scores are trending down by {delta:+.1f} points"
    return f"cupping scores are stable ({delta:+.1f} points)"


def suggest_next_roast(
    conn: sqlite3.Connection, lot_id: Optional[int] = None
) -> Dict[str, Any]:
    roasts = store.list_roasts(conn, lot_id)
    cupped = [r for r in roasts if r["avg_cup_total"] is not None]
    losses = [float(r["weight_loss_pct"]) for r in roasts]
    cup_totals = [float(r["avg_cup_total"]) for r in cupped]

    scope = "all lots"
    green_remaining_g = None
    if lot_id is not None:
        lot = store.get_lot(conn, lot_id)
        scope = f"{lot['name']} (#{lot_id})"
        green_remaining_g = float(lot["remaining_weight_g"])

    result: Dict[str, Any] = {
        "scope": scope,
        "sample_size": len(roasts),
        "cupped_sample_size": len(cupped),
        "avg_weight_loss_pct": _average(losses),
        "min_weight_loss_pct": min(losses) if losses else None,
        "max_weight_loss_pct": max(losses) if losses else None,
        "avg_cup_total": _average(cup_totals),
        "best_roast": None,
        "confidence": _confidence(len(cupped)),
        "trend": _trend(cupped),
        "green_remaining_g": green_remaining_g,
        "recommendations": [],
    }

    if not roasts:
        result["recommendations"] = [
            "No roasts logged yet. Add a batch with 'roast add' before asking for adjustments."
        ]
        return result

    best = max(cupped, key=lambda roast: (float(roast["avg_cup_total"]), roast["id"])) if cupped else None
    baseline = best or sorted(roasts, key=lambda roast: (roast["roast_date"], roast["id"]))[-1]
    result["best_roast"] = best
    result["baseline_roast"] = baseline

    recommendations: List[str] = []

    if best is not None:
        recommendations.append(
            "Repeat the best cupped baseline: roast #{} on {} using {} at {:.1f}% weight "
            "loss; it scored {:.1f}/80. Change only one variable next time.".format(
                best["id"],
                best["roast_date"],
                best["lot_name"],
                float(best["weight_loss_pct"]),
                float(best["avg_cup_total"]),
            )
        )
    else:
        recommendations.append(
            "No cupping scores yet. Cup the latest roast after 24-48 hours rest, then log scores "
            "with 'cupping add' so advice can be driven by taste instead of timing alone."
        )

    loss = float(baseline["weight_loss_pct"])
    if loss < TARGET_LOSS_LOW:
        recommendations.append(
            f"Baseline weight loss is {loss:.1f}%, below the {TARGET_LOSS_LOW:.0f}-"
            f"{TARGET_LOSS_HIGH:.0f}% heuristic window. Extend total roast time by 20-30 seconds "
            "or raise drop temperature by 3-5 C to develop more sweetness."
        )
    elif loss > TARGET_LOSS_HIGH:
        recommendations.append(
            f"Baseline weight loss is {loss:.1f}%, above the {TARGET_LOSS_LOW:.0f}-"
            f"{TARGET_LOSS_HIGH:.0f}% heuristic window. Shorten total roast time by 20-30 seconds "
            "or lower charge temperature by 5 C to protect acidity."
        )
    else:
        recommendations.append(
            f"Keep weight loss near {loss:.1f}%; it sits inside the {TARGET_LOSS_LOW:.0f}-"
            f"{TARGET_LOSS_HIGH:.0f}% heuristic window for this baseline."
        )

    first_crack = baseline["first_crack_sec"]
    if first_crack is None:
        first_crack = baseline["profile_first_crack_sec"]
    total_time = baseline["total_time_sec"]
    if (
        total_time is None
        and first_crack is not None
        and baseline["profile_development_sec"] is not None
    ):
        total_time = int(first_crack) + int(baseline["profile_development_sec"])
    if first_crack is not None and total_time is not None and int(total_time) > 0:
        development = (int(total_time) - int(first_crack)) / int(total_time) * 100.0
        if development < TARGET_DEVELOPMENT_LOW:
            recommendations.append(
                f"Development is only {development:.0f}% of total time. Extend development toward "
                f"{TARGET_DEVELOPMENT_LOW:.0f}-{TARGET_DEVELOPMENT_HIGH:.0f}% by dropping 20-30 "
                "seconds later."
            )
        elif development > TARGET_DEVELOPMENT_HIGH:
            recommendations.append(
                f"Development is {development:.0f}% of total time. Shorten it toward "
                f"{TARGET_DEVELOPMENT_LOW:.0f}-{TARGET_DEVELOPMENT_HIGH:.0f}% by dropping 20-30 "
                "seconds earlier."
            )
        else:
            recommendations.append(
                f"Development time is in a reasonable range at {development:.0f}% of total roast."
            )

    charge_temp = baseline["charge_temp_c"]
    if charge_temp is None:
        charge_temp = baseline["profile_charge_temp_c"]
    if charge_temp is not None:
        recommendations.append(
            f"Start the next batch at {float(charge_temp):.0f} C charge temperature, "
            "matching the baseline roast or its linked profile."
        )

    if result["avg_cup_total"] is not None and float(result["avg_cup_total"]) < 60.0:
        recommendations.append(
            f"Average cupping is {float(result['avg_cup_total']):.1f}/80. Let the coffee rest, "
            "cup again, and adjust one variable at a time instead of changing the whole profile."
        )

    if len(cupped) == 1:
        recommendations.append(
            "Only one cupped roast is available, so treat these as a hypothesis rather than a trend."
        )

    if green_remaining_g is not None:
        batch_size = float(baseline["charge_weight_g"])
        batches = int(green_remaining_g // batch_size) if batch_size > 0 else 0
        recommendations.append(
            f"Green inventory remaining: {green_remaining_g:.0f} g, about {batches} more "
            f"{batch_size:.0f} g {_plural(batches, 'batch', 'batches')}."
        )

    if result["cupped_sample_size"] >= 4:
        recommendations.append(f"Trend check: {result['trend']}.")

    result["recommendations"] = recommendations
    return result
