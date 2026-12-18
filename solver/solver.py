"""Shaadi Seating Solver: assigns families to wedding tables using greedy constraint satisfaction."""

import copy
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

    # Guarantee no elderly family stays at a non-warm table if a warm table can legally take them
    table_map = {t["id"]: t for t in tables}
    warm_tables = [t for t in tables if t["warm"]]
    for fam in ordered:
        if not fam["elderly"]:
            continue
        fid = fam["family_id"]
        cur_tid = assignments[fid]["table_id"]
        if cur_tid is None or table_map[cur_tid]["warm"]:
            continue
        valid_warm = [t for t in warm_tables if _can_fit(fam, t["id"], state, conflicts)]
        if valid_warm:
            new_t = min(valid_warm, key=lambda t: _rank_table(fam, t, state))
            _remove(fam, cur_tid, state)
            _place(fam, new_t["id"], state)
            assignments[fid]["table_id"] = new_t["id"]
            assignments[fid]["reason"] = _seat_reason(fam, new_t)

    return {"assignments": assignments, "unseated": unseated}


def _normalize_family(g):
    """Normalize a single guest family dict."""
    return {
        "family_id": g["family_id"],
        "family_name": g.get("family_name", g["family_id"]),
        "size": int(g["size"]),
        "elderly": _is_elderly(g.get("elderly", False)),
        "wheelchair_count": int(g.get("wheelchair_count", 0)),
        "keep_apart_from": (g.get("keep_apart_from") or "").strip(),
    }


def _can_fit(fam, tid, state, conflicts):
    """Return True if fam satisfies all hard rules at table tid."""
    s = state[tid]
    return (
        s["cap"] >= fam["size"]
        and s["wc"] >= fam["wheelchair_count"]
        and s["seated"].isdisjoint(conflicts[fam["family_id"]])
    )


def _rank_table(fam, table, state):
    """Ranking key matching solve() preferences: warmth, wheelchair preservation, best-fit."""
    tid = table["id"]
    return (
        0 if (fam["elderly"] and table["warm"]) or (not fam["elderly"] and not table["warm"]) else 1,
        state[tid]["wc"] if fam["wheelchair_count"] == 0 else 0,
        state[tid]["cap"] - fam["size"],
        tid,
    )


def _place(fam, tid, state):
    """Place fam at table tid in state."""
    state[tid]["cap"] -= fam["size"]
    state[tid]["wc"] -= fam["wheelchair_count"]
    state[tid]["seated"].add(fam["family_id"])


def _remove(fam, tid, state):
    """Remove fam from table tid in state."""
    state[tid]["cap"] += fam["size"]
    state[tid]["wc"] += fam["wheelchair_count"]
    state[tid]["seated"].remove(fam["family_id"])


def _apply_moves(plan, late_fam, late_tid, moves, table_map):
    """Build a new plan dict after applying moves and seating late_fam."""
    new_assignments = copy.deepcopy(plan["assignments"])
    new_unseated = copy.deepcopy(plan.get("unseated", []))
    moved_records = []

    for fam, t_from, t_to in moves:
        new_assignments[fam["family_id"]]["table_id"] = t_to
        new_assignments[fam["family_id"]]["reason"] = _seat_reason(fam, table_map[t_to])
        moved_records.append({
            "family_id": fam["family_id"],
            "family_name": fam["family_name"],
            "from_table": t_from,
            "to_table": t_to,
            "reason": f"Moved from {t_from} to {t_to} to make room for {late_fam['family_id']}",
        })

    new_assignments[late_fam["family_id"]] = {
        "family_name": late_fam["family_name"],
        "table_id": late_tid,
        "reason": _seat_reason(late_fam, table_map[late_tid]),
    }

    return {
        "assignments": new_assignments,
        "unseated": new_unseated,
        "moved": moved_records,
        "added": True,
        "reason": f"Seated {late_fam['family_id']} at {late_tid} with {len(moved_records)} move(s)",
    }


def add_late_family(plan, family, guests, tables):
    """Insert a late RSVP family into an existing plan with at most 2 moves.

    Tries 0 moves first, then 1 move, then 2 moves. If no valid placement is found
    within 2 moves, returns the old plan unchanged with an explanation.
    """
    late_fam = _normalize_family(family)
    all_guests = [_normalize_family(g) for g in guests]
    fam_map = {f["family_id"]: f for f in all_guests}
    fam_map[late_fam["family_id"]] = late_fam

    conflicts = _build_conflicts(list(fam_map.values()))
    table_map = {t["id"]: t for t in tables}

    # Rebuild current table state from existing plan
    state = {
        t["id"]: {"cap": int(t["capacity"]), "wc": int(t["wheelchair_spaces"]), "seated": set()}
        for t in tables
    }
    seated_fams = []
    for fid, info in plan["assignments"].items():
        tid = info.get("table_id")
        if tid is not None and fid in fam_map:
            _place(fam_map[fid], tid, state)
            seated_fams.append((fam_map[fid], tid))

    # 0 moves: try seating directly into any free space
    direct = [t for t in tables if _can_fit(late_fam, t["id"], state, conflicts)]
    if direct:
        best = min(direct, key=lambda t: _rank_table(late_fam, t, state))
        return _apply_moves(plan, late_fam, best["id"], [], table_map)

    # 1 move: move one seated family f1 from t_from -> t_to, then seat late_fam
    for f1, t_from in seated_fams:
        _remove(f1, t_from, state)
        dests = [t for t in tables if t["id"] != t_from and _can_fit(f1, t["id"], state, conflicts)]
        for t_to in sorted(dests, key=lambda t: _rank_table(f1, t, state)):
            _place(f1, t_to["id"], state)
            cands = [t for t in tables if _can_fit(late_fam, t["id"], state, conflicts)]
            if cands:
                best = min(cands, key=lambda t: _rank_table(late_fam, t, state))
                return _apply_moves(plan, late_fam, best["id"], [(f1, t_from, t_to["id"])], table_map)
            _remove(f1, t_to["id"], state)
        _place(f1, t_from, state)

    # 2 moves: either two families leave target table, or f1 leaves target -> t_b after f2 leaves t_b
    for target in tables:
        tid = target["id"]
        if target["capacity"] < late_fam["size"] or target["wheelchair_spaces"] < late_fam["wheelchair_count"]:
            continue
        at_target = [fam_map[fid] for fid in sorted(state[tid]["seated"])]

        # Case A: move two families (f1, f2) out of target table
        for i in range(len(at_target)):
            f1 = at_target[i]
            _remove(f1, tid, state)
            for j in range(i + 1, len(at_target)):
                f2 = at_target[j]
                _remove(f2, tid, state)
                if _can_fit(late_fam, tid, state, conflicts):
                    _place(late_fam, tid, state)
                    for t1 in [t for t in tables if t["id"] != tid and _can_fit(f1, t["id"], state, conflicts)]:
                        _place(f1, t1["id"], state)
                        for t2 in [t for t in tables if t["id"] != tid and _can_fit(f2, t["id"], state, conflicts)]:
                            return _apply_moves(
                                plan, late_fam, tid, [(f1, tid, t1["id"]), (f2, tid, t2["id"])], table_map
                            )
                        _remove(f1, t1["id"], state)
                    _remove(late_fam, tid, state)
                _place(f2, tid, state)
            _place(f1, tid, state)

        # Case B: move f1 from target -> t_b by moving f2 from t_b -> t_d
        for f1 in at_target:
            _remove(f1, tid, state)
            if _can_fit(late_fam, tid, state, conflicts):
                _place(late_fam, tid, state)
                for tb in tables:
                    tb_id = tb["id"]
                    if tb_id == tid or tb["capacity"] < f1["size"] or tb["wheelchair_spaces"] < f1["wheelchair_count"]:
                        continue
                    at_tb = [fam_map[fid] for fid in sorted(state[tb_id]["seated"])]
                    for f2 in at_tb:
                        _remove(f2, tb_id, state)
                        if _can_fit(f1, tb_id, state, conflicts):
                            _place(f1, tb_id, state)
                            for td in [t for t in tables if t["id"] != tb_id and _can_fit(f2, t["id"], state, conflicts)]:
                                return _apply_moves(
                                    plan, late_fam, tid, [(f1, tid, tb_id), (f2, tb_id, td["id"])], table_map
                                )
                            _remove(f1, tb_id, state)
                        _place(f2, tb_id, state)
                _remove(late_fam, tid, state)
            _place(f1, tid, state)

    # No plan found within 2 moves: keep old plan unchanged and explain why
    why = _unseated_reason(late_fam, tables, state, conflicts)
    return {
        "assignments": copy.deepcopy(plan["assignments"]),
        "unseated": copy.deepcopy(plan.get("unseated", [])),
        "moved": [],
        "added": False,
        "reason": f"Could not seat {late_fam['family_id']} within 2 moves: {why}",
    }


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
