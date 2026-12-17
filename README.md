# Shaadi Seating Solver

A winter-themed wedding seating planner built for an AWS hackathon. It assigns family groups to tables while respecting hard constraints (table capacity, wheelchair spaces, keeping families together, and separating conflicting families) and preferences (giving elderly families warm tables).

## Project Structure

- `solver/` — Pure Python (standard library) seating solver, sample data (`guests.csv`, `tables.json`), and unit tests (`test_solver.py`).
- `web/` — Frontend web app (coming in a later step).
- `lambda/` — AWS Lambda backend (coming in a later step).

## Running the Solver & Tests

```bash
python solver/solver.py
python -m unittest discover -s solver -v
```
