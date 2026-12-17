"""Unit tests for Shaadi Seating Solver."""

import unittest
from pathlib import Path

from solver import load_guests, load_tables, solve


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


if __name__ == "__main__":
    unittest.main()
