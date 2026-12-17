"""Shaadi Seating Solver: assigns families to wedding tables using greedy constraint satisfaction."""

import csv
import json
from collections import defaultdict
from pathlib import Path


def _is_elderly(value):
    """Normalize elderly flag from CSV ('yes'/'no') or Python bool."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"yes", "true", "1"}


def load_guests(csv_path):
    """Load guest families from a CSV file."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        return [
            {
                "family_id": row["family_id"].strip(),
                "family_name": row["family_name"].strip(),
                "size": int(row["size"]),
                "elderly": _is_elderly(row["elderly"]),
                "wheelchair_count": int(row["wheelchair_count"]),
                "keep_apart_from": row.get("keep_apart_from", "").strip(),
            }
            for row in csv.DictReader(f)
        ]


def load_tables(json_path):
    """Load table definitions from a JSON file."""
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)


def _build_conflicts(families):
    """Build a symmetric map of family_id -> set of family_ids to keep apart."""
    conflicts = defaultdict(set)
    for fam in families:
        fid = fam["family_id"]
        other = (fam.get("keep_apart_from") or "").strip()
        if other and other != fid:
            conflicts[fid].add(other)
            conflicts[other].add(fid)
    return conflicts


def _unseated_reason(fam, tables, state, conflicts):
    """Explain why a family could not be seated at any table."""
    size = fam["size"]
    wc = fam["wheelchair_count"]
    fid = fam["family_id"]

    if not any(t["capacity"] >= size for t in tables):
        return f"No table has enough total capacity for {size} guests"
    if not any(t["wheelchair_spaces"] >= wc for t in tables):
        return f"No table has {wc} wheelchair spaces"

    has_cap_and_wc = [
        t for t in tables
        if state[t["id"]]["cap"] >= size and state[t["id"]]["wc"] >= wc
    ]
    if has_cap_and_wc:
        return "All tables with enough space have a keep-apart conflict"

    if wc > 0 and any(state[t["id"]]["cap"] >= size for t in tables):
        return f"Tables with {size} seats lack {wc} remaining wheelchair spaces"

    return f"No table has {size} remaining seats together"


def _seat_reason(fam, table):
    """Build a short, human-readable reason for the table assignment."""
    notes = []
    if fam["elderly"]:
        notes.append("elderly preference met" if table["warm"] else "no warm table left")
    if fam["wheelchair_count"] > 0:
        notes.append(f"{fam['wheelchair_count']} wheelchair space(s)")
    if fam.get("keep_apart_from"):
        notes.append(f"kept apart from {fam['keep_apart_from']}")

    warmth = "warm table" if table["warm"] else "table"
    detail = f" ({', '.join(notes)})" if notes else f" (fits {fam['size']} guests)"
    return f"Seated at {warmth} {table['id']}{detail}"


def solve(guests, tables):
    """Assign each family to a single table, seating the most restricted families first.

    Hard rules:
      - Never exceed table capacity or wheelchair spaces.
      - Keep-apart families never share a table.
      - Every family stays together at one table.
    Preference:
      - Elderly families are placed at warm tables when available.
    """
    # Normalize guest records so solve() works with raw CSV dicts or Python dicts
    families = [
        {
            "family_id": g["family_id"],
            "family_name": g.get("family_name", g["family_id"]),
            "size": int(g["size"]),
            "elderly": _is_elderly(g.get("elderly", False)),
            "wheelchair_count": int(g.get("wheelchair_count", 0)),
            "keep_apart_from": (g.get("keep_apart_from") or "").strip(),
        }
        for g in guests
    ]

    conflicts = _build_conflicts(families)

    # Sort most restricted families first: wheelchairs -> conflicts -> elderly -> size
    ordered = sorted(
        families,
        key=lambda f: (
            -f["wheelchair_count"],
            -(1 if conflicts[f["family_id"]] else 0),
            -(1 if f["elderly"] else 0),
            -f["size"],
            f["family_id"],
        ),
    )

    # Track remaining capacity, wheelchair spaces, and seated family IDs per table
    state = {
        t["id"]: {
            "cap": int(t["capacity"]),
            "wc": int(t["wheelchair_spaces"]),
            "seated": set(),
        }
        for t in tables
    }

    assignments = {}
    unseated = []

    for fam in ordered:
        fid = fam["family_id"]
        size = fam["size"]
        wc = fam["wheelchair_count"]

        # Filter to tables that satisfy all hard rules
        candidates = [
            t for t in tables
            if state[t["id"]]["cap"] >= size
            and state[t["id"]]["wc"] >= wc
            and state[t["id"]]["seated"].isdisjoint(conflicts[fid])
        ]

        if not candidates:
            reason = _unseated_reason(fam, tables, state, conflicts)
            assignments[fid] = {
                "family_name": fam["family_name"],
                "table_id": None,
                "reason": reason,
            }
            unseated.append({
                "family_id": fid,
                "family_name": fam["family_name"],
                "size": size,
                "reason": reason,
            })
            continue

        # Rank valid tables: match warmth preference, save wheelchair tables, best-fit capacity
        best = min(
            candidates,
            key=lambda t: (
                0 if (fam["elderly"] and t["warm"]) or (not fam["elderly"] and not t["warm"]) else 1,
                state[t["id"]]["wc"] if wc == 0 else 0,
                state[t["id"]]["cap"] - size,
                t["id"],
            ),
        )

        tid = best["id"]
        state[tid]["cap"] -= size
        state[tid]["wc"] -= wc
        state[tid]["seated"].add(fid)

        assignments[fid] = {
            "family_name": fam["family_name"],
            "table_id": tid,
            "reason": _seat_reason(fam, best),
        }

    return {"assignments": assignments, "unseated": unseated}


if __name__ == "__main__":
    base = Path(__file__).parent
    guest_list = load_guests(base / "guests.csv")
    table_list = load_tables(base / "tables.json")
    result = solve(guest_list, table_list)

    seated_count = sum(1 for a in result["assignments"].values() if a["table_id"] is not None)
    total_guests = sum(g["size"] for g in guest_list)
    print(f"Seated {seated_count}/{len(guest_list)} families ({total_guests} guests total).")
    if result["unseated"]:
        print("Unseated families:")
        for u in result["unseated"]:
            print(f"  - {u['family_id']} ({u['family_name']}): {u['reason']}")
    else:
        print("All families seated!")
