"""Unit tests for Shaadi Seating Solver."""

import unittest
from pathlib import Path

from solver import add_late_family, load_guests, load_tables, solve


class TestShaadiSolver(unittest.TestCase):
    def test_never_exceed_capacity(self):
        guests = [
            {"family_id": "F1", "family_name": "A", "size": 4, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
            {"family_id": "F2", "family_name": "B", "size": 5, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        tables = [{"id": "T1", "capacity": 6, "warm": False, "wheelchair_spaces": 0}]
        result = solve(guests, tables)

        # Only one family fits in capacity 6 (F2 is larger so seated first; F1 cannot fit)
        self.assertEqual(result["assignments"]["F2"]["table_id"], "T1")
        self.assertIsNone(result["assignments"]["F1"]["table_id"])
        self.assertEqual(len(result["unseated"]), 1)
        self.assertEqual(result["unseated"][0]["family_id"], "F1")

    def test_never_exceed_wheelchair_spaces(self):
        guests = [
            {"family_id": "F1", "family_name": "A", "size": 2, "elderly": "no", "wheelchair_count": 2, "keep_apart_from": ""},
            {"family_id": "F2", "family_name": "B", "size": 2, "elderly": "no", "wheelchair_count": 1, "keep_apart_from": ""},
        ]
        tables = [
            {"id": "T1", "capacity": 10, "warm": False, "wheelchair_spaces": 2},
        ]
        result = solve(guests, tables)

        self.assertEqual(result["assignments"]["F1"]["table_id"], "T1")
        self.assertIsNone(result["assignments"]["F2"]["table_id"])
        self.assertIn("wheelchair", result["unseated"][0]["reason"].lower())

    def test_keep_apart_families_different_tables(self):
        guests = [
            {"family_id": "F1", "family_name": "A", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": "F2"},
            {"family_id": "F2", "family_name": "B", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        tables = [
            {"id": "T1", "capacity": 10, "warm": False, "wheelchair_spaces": 0},
            {"id": "T2", "capacity": 10, "warm": False, "wheelchair_spaces": 0},
        ]
        result = solve(guests, tables)

        t1 = result["assignments"]["F1"]["table_id"]
        t2 = result["assignments"]["F2"]["table_id"]
        self.assertIsNotNone(t1)
        self.assertIsNotNone(t2)
        self.assertNotEqual(t1, t2)

    def test_family_stays_together_no_splitting(self):
        # Two tables each have 3 seats (6 total), but a family of 5 must NOT be split
        tables = [
            {"id": "T1", "capacity": 3, "warm": False, "wheelchair_spaces": 0},
            {"id": "T2", "capacity": 3, "warm": False, "wheelchair_spaces": 0},
        ]
        guests = [
            {"family_id": "BIG", "family_name": "Big", "size": 5, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""}
        ]
        result = solve(guests, tables)

        self.assertIsNone(result["assignments"]["BIG"]["table_id"])
        self.assertEqual(len(result["unseated"]), 1)
        self.assertEqual(result["unseated"][0]["family_id"], "BIG")

    def test_elderly_preference_warm_table(self):
        guests = [
            {"family_id": "F1", "family_name": "Young", "size": 4, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
            {"family_id": "F2", "family_name": "Elderly", "size": 4, "elderly": "yes", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        tables = [
            {"id": "T_COLD", "capacity": 4, "warm": False, "wheelchair_spaces": 0},
            {"id": "T_WARM", "capacity": 4, "warm": True, "wheelchair_spaces": 0},
        ]
        result = solve(guests, tables)

        self.assertEqual(result["assignments"]["F2"]["table_id"], "T_WARM")
        self.assertEqual(result["assignments"]["F1"]["table_id"], "T_COLD")

    def test_sample_data_solves_all_hard_rules(self):
        base = Path(__file__).parent
        guests = load_guests(base / "guests.csv")
        tables = load_tables(base / "tables.json")
        result = solve(guests, tables)

        self.assertEqual(result["unseated"], [])

        table_map = {t["id"]: t for t in tables}
        guest_map = {g["family_id"]: g for g in guests}
        used_cap = {t["id"]: 0 for t in tables}
        used_wc = {t["id"]: 0 for t in tables}
        at_table = {t["id"]: set() for t in tables}

        for fid, info in result["assignments"].items():
            tid = info["table_id"]
            self.assertIsNotNone(tid)
            self.assertTrue(info["reason"])
            used_cap[tid] += guest_map[fid]["size"]
            used_wc[tid] += guest_map[fid]["wheelchair_count"]
            at_table[tid].add(fid)

        for tid, t in table_map.items():
            self.assertLessEqual(used_cap[tid], t["capacity"])
            self.assertLessEqual(used_wc[tid], t["wheelchair_spaces"])

        for g in guests:
            other = g["keep_apart_from"]
            if other:
                self.assertNotEqual(
                    result["assignments"][g["family_id"]]["table_id"],
                    result["assignments"][other]["table_id"],
                )

    def test_late_rsvp_fits_with_no_moves(self):
        guests = [
            {"family_id": "F1", "family_name": "A", "size": 4, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        tables = [{"id": "T1", "capacity": 8, "warm": False, "wheelchair_spaces": 0}]
        plan = solve(guests, tables)

        late = {"family_id": "F2", "family_name": "Late", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""}
        new_plan = add_late_family(plan, late, guests, tables)

        self.assertTrue(new_plan["added"])
        self.assertEqual(new_plan["moved"], [])
        self.assertEqual(new_plan["assignments"]["F2"]["table_id"], "T1")

    def test_late_rsvp_needs_one_move(self):
        # T1 (cap 6) has F1 (size 3) + F2 (size 2) = 5 used, 1 free.
        # T2 (cap 6) has F3 (size 4) = 4 used, 2 free.
        # Late family F4 (size 4) needs a table: move F2 (size 2) from T1 -> T2, then F4 fits at T1!
        guests = [
            {"family_id": "F1", "family_name": "A", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
            {"family_id": "F2", "family_name": "B", "size": 2, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
            {"family_id": "F3", "family_name": "C", "size": 4, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        tables = [
            {"id": "T1", "capacity": 6, "warm": False, "wheelchair_spaces": 0},
            {"id": "T2", "capacity": 6, "warm": False, "wheelchair_spaces": 0},
        ]
        # Start with a plan where F1 and F2 are at T1, and F3 is at T2
        plan = {
            "assignments": {
                "F1": {"family_name": "A", "table_id": "T1", "reason": "initial"},
                "F2": {"family_name": "B", "table_id": "T1", "reason": "initial"},
                "F3": {"family_name": "C", "table_id": "T2", "reason": "initial"},
            },
            "unseated": [],
        }

        late = {"family_id": "F4", "family_name": "Late", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""}
        new_plan = add_late_family(plan, late, guests, tables)

        self.assertTrue(new_plan["added"])
        self.assertEqual(len(new_plan["moved"]), 1)
        self.assertEqual(new_plan["moved"][0]["family_id"], "F2")
        self.assertEqual(new_plan["moved"][0]["from_table"], "T1")
        self.assertEqual(new_plan["moved"][0]["to_table"], "T2")
        self.assertEqual(new_plan["assignments"]["F4"]["table_id"], "T1")

    def test_late_rsvp_impossible_keeps_old_plan(self):
        guests = [
            {"family_id": "F1", "family_name": "A", "size": 6, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        tables = [{"id": "T1", "capacity": 6, "warm": False, "wheelchair_spaces": 0}]
        plan = solve(guests, tables)

        late = {"family_id": "F2", "family_name": "Late", "size": 4, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""}
        new_plan = add_late_family(plan, late, guests, tables)

        self.assertFalse(new_plan["added"])
        self.assertEqual(new_plan["moved"], [])
        self.assertEqual(new_plan["assignments"], plan["assignments"])
        self.assertNotIn("F2", new_plan["assignments"])
        self.assertTrue(new_plan["reason"])

    def test_late_rsvp_keep_apart_both_directions(self):
        tables = [
            {"id": "T1", "capacity": 10, "warm": False, "wheelchair_spaces": 0},
            {"id": "T2", "capacity": 10, "warm": False, "wheelchair_spaces": 0},
        ]

        # Direction 1: late family lists existing family F1 in keep_apart_from
        guests1 = [
            {"family_id": "F1", "family_name": "A", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""},
        ]
        plan1 = solve(guests1, tables)
        late1 = {"family_id": "F2", "family_name": "Late", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": "F1"}
        res1 = add_late_family(plan1, late1, guests1, tables)
        self.assertTrue(res1["added"])
        self.assertNotEqual(res1["assignments"]["F1"]["table_id"], res1["assignments"]["F2"]["table_id"])

        # Direction 2: existing family F1 lists late family F2 in keep_apart_from
        guests2 = [
            {"family_id": "F1", "family_name": "A", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": "F2"},
        ]
        plan2 = solve(guests2, tables)
        late2 = {"family_id": "F2", "family_name": "Late", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""}
        res2 = add_late_family(plan2, late2, guests2, tables)
        self.assertTrue(res2["added"])
        self.assertNotEqual(res2["assignments"]["F1"]["table_id"], res2["assignments"]["F2"]["table_id"])

    def test_no_elderly_at_non_warm_when_warm_available(self):
        base = Path(__file__).parent
        guests = load_guests(base / "guests.csv")
        tables = load_tables(base / "tables.json")
        result = solve(guests, tables)

        table_map = {t["id"]: t for t in tables}
        guest_map = {g["family_id"]: g for g in guests}

        for fid, info in result["assignments"].items():
            tid = info["table_id"]
            if guest_map[fid]["elderly"] and tid is not None:
                self.assertTrue(
                    table_map[tid]["warm"],
                    f"Elderly family {fid} placed at non-warm table {tid}",
                )


if __name__ == "__main__":
    unittest.main()
