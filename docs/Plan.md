# Implementation Plan

1. **Project setup**
   - Scaffold Python backend (FastAPI), minimal React frontend, Dockerfiles, and `docker-compose.yml`.
   - Mount sample inputs and generated output as shared volumes.

2. **Domain model & configuration**
   - Typed models for servers, requests, events, and simulation config.
   - Load `example-data/servers.json` / `example-data/requests.csv` from a configurable, API-managed store.

3. **Deterministic simulation engine**
   - Tick-based scheduler with per-tick ordering: arrivals → completions → queue scheduling → CPU allocation.
   - FIFO queue, sorted requests by `(t, request_id)`; deterministic server choice (e.g., fewest running requests, then id).
   - Enforce CPU, memory, and per-tick start-rate limits; emit lifecycle events to `example-data/run.jsonl`.

4. **Backend APIs**
   - Server CRUD endpoints backed by JSON file storage.
   - Run endpoint to trigger simulation and overwrite `example-data/run.jsonl`.
   - Endpoint(s) to fetch servers and latest run/results for the dashboard.

5. **Dashboard**
   - Server table with add/edit/delete forms.
   - Run simulation button and basic trace/metrics view (optional polish).

6. **Validation & documentation**
   - Verify generated traces with `../validate_run.py`; add tests for determinism and constraint handling.
   - Write README with Docker-only run instructions, design decisions, assumptions, and AI usage notes.
