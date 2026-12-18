"""Local unit tests for lambda/lambda_function.py without calling AWS."""

import json
import unittest
from unittest.mock import patch

import lambda_function


class FakeDynamoTable:
    """In-memory mock of boto3 DynamoDB Table supporting put_item and get_item."""

    def __init__(self):
        self.items = {}

    def put_item(self, Item):
        self.items[Item["plan_id"]] = Item

    def get_item(self, Key):
        item = self.items.get(Key["plan_id"])
        return {"Item": item} if item else {}


def _make_event(method, path, body=None):
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": method, "path": path}},
        "body": json.dumps(body) if isinstance(body, dict) else (body or ""),
        "isBase64Encoded": False,
    }


class TestLambdaHandler(unittest.TestCase):
    def setUp(self):
        self.fake_table = FakeDynamoTable()
        self.guests = [
            {"family_id": "F1", "family_name": "Sharma", "size": 4, "elderly": "yes", "wheelchair_count": 0, "keep_apart_from": ""}
        ]
        self.tables = [
            {"id": "T1", "capacity": 8, "warm": True, "wheelchair_spaces": 1}
        ]

    def test_solve_saves_to_dynamodb_and_no_cors_headers(self):
        event = _make_event("POST", "/solve", {"guests": self.guests, "tables": self.tables})
        with patch.object(lambda_function, "_get_table", return_value=self.fake_table):
            resp = lambda_function.lambda_handler(event, None)

        self.assertEqual(resp["statusCode"], 200)
        self.assertNotIn("Access-Control-Allow-Origin", resp["headers"])
        body = json.loads(resp["body"])
        self.assertIn("plan_id", body)
        self.assertEqual(body["assignments"]["F1"]["table_id"], "T1")

        stored = self.fake_table.items[body["plan_id"]]
        self.assertIsInstance(stored["plan"], str)
        self.assertIn("assignments", json.loads(stored["plan"]))

    def test_late_rsvp_via_plan_id_and_direct_plan(self):
        with patch.object(lambda_function, "_get_table", return_value=self.fake_table):
            solve_resp = lambda_function.lambda_handler(
                _make_event("POST", "/solve", {"guests": self.guests, "tables": self.tables}),
                None,
            )
            solve_body = json.loads(solve_resp["body"])
            plan_id = solve_body["plan_id"]

            late = {"family_id": "F2", "family_name": "Patel", "size": 3, "elderly": "no", "wheelchair_count": 0, "keep_apart_from": ""}

            # Using plan_id (DynamoDB GetItem)
            r1 = lambda_function.lambda_handler(
                _make_event("POST", "/late-rsvp", {"plan_id": plan_id, "family": late, "guests": self.guests, "tables": self.tables}),
                None,
            )
            self.assertEqual(r1["statusCode"], 200)
            b1 = json.loads(r1["body"])
            self.assertTrue(b1["added"])
            self.assertEqual(b1["moved"], [])
            self.assertIn("plan_id", b1)

            # Using direct plan object (matching server.py)
            r2 = lambda_function.lambda_handler(
                _make_event("POST", "/late-rsvp", {"plan": solve_body, "family": late, "guests": self.guests, "tables": self.tables}),
                None,
            )
            self.assertEqual(r2["statusCode"], 200)
            self.assertTrue(json.loads(r2["body"])["added"])

    def test_rejects_invalid_and_large_requests(self):
        with patch.object(lambda_function, "_get_table", return_value=self.fake_table):
            # Non-POST
            r_get = lambda_function.lambda_handler(_make_event("GET", "/solve"), None)
            self.assertEqual(r_get["statusCode"], 405)

            # Unknown path
            r_404 = lambda_function.lambda_handler(_make_event("POST", "/unknown", {}), None)
            self.assertEqual(r_404["statusCode"], 404)

            # Invalid JSON
            r_bad_json = lambda_function.lambda_handler(_make_event("POST", "/solve", "{not-json"), None)
            self.assertEqual(r_bad_json["statusCode"], 400)

            # Empty guests
            r_empty = lambda_function.lambda_handler(_make_event("POST", "/solve", {"guests": [], "tables": self.tables}), None)
            self.assertEqual(r_empty["statusCode"], 400)

            # Oversized body (> 512 KB)
            huge = "x" * (520 * 1024)
            r_big = lambda_function.lambda_handler(_make_event("POST", "/solve", huge), None)
            self.assertEqual(r_big["statusCode"], 413)


if __name__ == "__main__":
    unittest.main()
