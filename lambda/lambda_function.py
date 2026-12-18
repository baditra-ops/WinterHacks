"""AWS Lambda Function URL handler for Shaadi Seating Solver."""

import base64
import json
import os
import sys
import uuid
from pathlib import Path

# Allow importing solver.py both when packaged in function.zip and when run locally
_HERE = Path(__file__).resolve().parent
_SOLVER_DIR = _HERE.parent / "solver"
if _SOLVER_DIR.is_dir() and str(_SOLVER_DIR) not in sys.path:
    sys.path.insert(0, str(_SOLVER_DIR))

from solver import add_late_family, solve  # noqa: E402

TABLE_NAME = os.environ.get("PLANS_TABLE", "shaadi-plans")
MAX_BODY_BYTES = 512 * 1024  # 512 KB
MAX_FAMILIES = 500
MAX_TABLES = 200


def _get_table():
    """Return the DynamoDB Table resource (lazy-imports boto3 for AWS runtime)."""
    import boto3

    return boto3.resource("dynamodb").Table(TABLE_NAME)


def _response(status_code, payload):
    """Build a Lambda Function URL JSON response without CORS headers."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload),
    }


def _parse_body(event):
    """Decode and validate the JSON request body."""
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")

    if len(raw.encode("utf-8")) > MAX_BODY_BYTES:
        raise OverflowError("Request body is too large (max 512 KB).")

    if not raw.strip():
        return {}
    return json.loads(raw)


def _validate_guests_and_tables(guests, tables):
    """Validate guest and table lists and enforce size limits."""
    if not isinstance(guests, list) or not isinstance(tables, list):
        raise ValueError("Body must include 'guests' and 'tables' lists.")
    if len(guests) == 0 or len(tables) == 0:
        raise ValueError("'guests' and 'tables' must not be empty.")
    if len(guests) > MAX_FAMILIES:
        raise OverflowError(f"Too many families ({len(guests)} > {MAX_FAMILIES}).")
    if len(tables) > MAX_TABLES:
        raise OverflowError(f"Too many tables ({len(tables)} > {MAX_TABLES}).")

    for i, g in enumerate(guests):
        if not isinstance(g, dict) or not g.get("family_id"):
            raise ValueError(f"Guest at index {i} must be an object with 'family_id'.")
        if int(g.get("size", 0)) <= 0:
            raise ValueError(f"Guest '{g['family_id']}' must have size > 0.")

    for i, t in enumerate(tables):
        if not isinstance(t, dict) or not t.get("id"):
            raise ValueError(f"Table at index {i} must be an object with 'id'.")
        if int(t.get("capacity", 0)) <= 0:
            raise ValueError(f"Table '{t['id']}' must have capacity > 0.")


def _save_plan(table, plan_data):
    """Store a plan JSON string in DynamoDB and return its generated plan_id."""
    plan_id = uuid.uuid4().hex[:12]
    table.put_item(Item={"plan_id": plan_id, "plan": json.dumps(plan_data)})
    return plan_id


def lambda_handler(event, context):
    """Handle POST /solve and POST /late-rsvp from a Lambda Function URL."""
    http_info = event.get("requestContext", {}).get("http", {})
    method = (http_info.get("method") or event.get("httpMethod") or "").upper()
    path = event.get("rawPath") or http_info.get("path") or event.get("path") or "/"

    if method != "POST":
        return _response(405, {"error": "Method not allowed. Use POST."})

    try:
        data = _parse_body(event)
    except OverflowError as exc:
        return _response(413, {"error": str(exc)})
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        return _response(400, {"error": f"Invalid JSON body: {exc}"})

    if not isinstance(data, dict):
        return _response(400, {"error": "JSON body must be an object."})

    if path == "/solve":
        guests = data.get("guests")
        tables = data.get("tables")
        try:
            _validate_guests_and_tables(guests, tables)
            result = solve(guests, tables)
            plan_id = _save_plan(_get_table(), result)
            return _response(200, {**result, "plan_id": plan_id})
        except OverflowError as exc:
            return _response(413, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            return _response(400, {"error": str(exc)})
        except Exception as exc:
            return _response(500, {"error": f"Internal error: {exc}"})

    if path == "/late-rsvp":
        guests = data.get("guests")
        tables = data.get("tables")
        family = data.get("family")
        plan = data.get("plan")
        plan_id = data.get("plan_id")

        try:
            _validate_guests_and_tables(guests, tables)
            if not isinstance(family, dict) or not family.get("family_id") or int(family.get("size", 0)) <= 0:
                raise ValueError("Body must include a valid 'family' object with 'family_id' and size > 0.")

            db_table = _get_table()
            if plan is None and plan_id:
                resp = db_table.get_item(Key={"plan_id": str(plan_id)})
                item = resp.get("Item")
                if not item:
                    return _response(404, {"error": f"Plan '{plan_id}' not found."})
                plan = json.loads(item["plan"])

            if not isinstance(plan, dict) or "assignments" not in plan:
                raise ValueError("Body must include 'plan' (or a valid 'plan_id').")

            result = add_late_family(plan, family, guests, tables)
            new_plan_id = _save_plan(
                db_table,
                {"assignments": result["assignments"], "unseated": result["unseated"]},
            )
            return _response(200, {**result, "plan_id": new_plan_id})
        except OverflowError as exc:
            return _response(413, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            return _response(400, {"error": str(exc)})
        except Exception as exc:
            return _response(500, {"error": f"Internal error: {exc}"})

    return _response(404, {"error": "Not found. Supported paths: /solve, /late-rsvp"})
