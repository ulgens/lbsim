# NiceGUI Demo

A very small NiceGUI prototype for the load balancer simulation dashboard.

## What it demonstrates

- A simple dashboard layout (hero header, KPI cards, chart, and panels)
- Viewing servers from `data/servers.json`
- Adding, editing, and deleting servers
- Running a simplified deterministic simulation over `data/requests.csv`
- Showing summary metrics and the generated `run.jsonl` trace

## Tooling

- **uv** for Python environment/dependency management (`pyproject.toml`, `uv.lock` when generated)
- Pinned demo dependency (current latest at time of creation):
  - `nicegui==4.1.0`

## Run

```bash
cd demos/nicegui_demo
uv sync
uv run python app.py
```

Then open `http://localhost:8080`.

## Notes

- This is a **demo**, not the full assignment implementation.
- The simulation logic in `sim.py` is intentionally simplified to show the UI shape and flow.
- NiceGUI uses callbacks/state instead of Streamlit script reruns, which makes CRUD interactions more straightforward.
- For the real project, the UI should call/share the backend service layer rather than writing files directly from UI handlers where possible.
