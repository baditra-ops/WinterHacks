"""Local HTTP API server for Shaadi Seating Solver (standard library only)."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from solver import add_late_family, load_guests, load_tables, solve

BASE_DIR = Path(__file__).parent


class SolverHandler(BaseHTTPRequestHandler):
    """Handles CORS, sample data loading, POST /solve, and POST /late-rsvp."""

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_OPTIONS(self):
        self._send_json(204, {})

    def do_GET(self):
        if self.path == "/sample":
            try:
                guests = load_guests(BASE_DIR / "guests.csv")
                tables = load_tables(BASE_DIR / "tables.json")
                self._send_json(200, {"guests": guests, "tables": tables})
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to load sample data: {exc}"})
            return

        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        try:
            data = self._read_json()
        except json.JSONDecodeError as exc:
            self._send_json(400, {"error": f"Invalid JSON body: {exc}"})
            return

        if self.path == "/solve":
            guests = data.get("guests")
            tables = data.get("tables")
            if not isinstance(guests, list) or not isinstance(tables, list):
                self._send_json(400, {"error": "Body must include 'guests' and 'tables' lists"})
                return
            try:
                result = solve(guests, tables)
                self._send_json(200, result)
            except Exception as exc:
                self._send_json(400, {"error": f"Solve failed: {exc}"})
            return

        if self.path == "/late-rsvp":
            plan = data.get("plan")
            family = data.get("family")
            guests = data.get("guests")
            tables = data.get("tables")
            if not all([isinstance(plan, dict), isinstance(family, dict), isinstance(guests, list), isinstance(tables, list)]):
                self._send_json(400, {"error": "Body must include 'plan', 'family', 'guests', and 'tables'"})
                return
            try:
                result = add_late_family(plan, family, guests, tables)
                self._send_json(200, result)
            except Exception as exc:
                self._send_json(400, {"error": f"Late RSVP failed: {exc}"})
            return

        self._send_json(404, {"error": "Not found"})

    def log_message(self, format, *args):
        print(f"[solver-server] {self.address_string()} - {format % args}")


def run(host="127.0.0.1", port=8000):
    server = HTTPServer((host, port), SolverHandler)
    print(f"Shaadi Seating Solver API listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    run()
