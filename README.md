# Shaadi Seating Solver

A winter-night wedding seating planner built for an AWS hackathon. It assigns family groups to round tables while enforcing hard rules (table capacity, wheelchair spaces, keeping families together, and separating keep-apart families in both directions), placing elderly families at warm tables, and supporting minimal-move **Late RSVPs**.

## Architecture

- **Frontend (`web/`)**: React + Vite app hosted on **AWS Amplify Hosting**, featuring an interactive round-table floor plan, family search, seat-by-seat solver reasons, and Late RSVP handling.
- **API & Solver (`lambda/` + `solver/`)**: Python standard-library constraint solver deployed as an **AWS Lambda** function exposed via a **Lambda Function URL** (`POST /solve`, `POST /late-rsvp`).
- **Persistence (DynamoDB)**: Solved seating plans are stored as JSON in an **Amazon DynamoDB** table (`shaadi-plans`, partition key `plan_id`).

## How AWS is used

1. **AWS Amplify Hosting** builds `web/` (`npm ci` and `npm run build` via `amplify.yml`) and serves the static React app globally over HTTPS.
2. **AWS Lambda (Function URL)** runs the Python seating solver on demand with zero server management and enforces request validation and size limits.
3. **Amazon DynamoDB** (`shaadi-plans`, on-demand capacity) persists each solved or updated seating plan by `plan_id` using least-privilege `GetItem` and `PutItem` permissions.

## Running Locally

1. **Run the unit tests**:
   ```bash
   python -m unittest discover -s solver -v
   python -m unittest discover -s lambda -v
   ```

2. **Start the local Python solver server** (Terminal 1):
   ```bash
   python solver/server.py
   ```

3. **Start the React + Vite frontend** (Terminal 2):
   ```bash
   cd web
   VITE_API_URL=http://127.0.0.1:8000 npm run dev
   ```
   *(On Windows PowerShell: `$env:VITE_API_URL="http://127.0.0.1:8000"; npm run dev`)*
