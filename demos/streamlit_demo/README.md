# Streamlit Demo

A very small Streamlit prototype for the load balancer simulation dashboard.

## What it demonstrates

- A simple dashboard layout (hero header, KPI cards, chart, and panels)
- Viewing servers from `data/servers.json`
- Adding, editing, and deleting servers
- Running a simplified deterministic simulation over `data/requests.csv`
- Showing summary metrics and the generated `run.jsonl` trace

## Tooling

- **uv** for Python environment/dependency management (`pyproject.toml`, `uv.lock` when generated)
- Pinned demo dependencies (current latest at time of creation):
  - `streamlit==1.67.0`
  - `pandas==3.1.1`

## Run

```bash
cd demos/streamlit_demo
uv sync
uv run streamlit run app.py
```

Then open the URL printed by Streamlit (usually `http://localhost:8501`).

## Notes

- This is a **demo**, not the full assignment implementation.
- The simulation logic in `sim.py` is intentionally simplified to show the UI shape and flow.
- For the real project, the dashboard should call the backend API instead of writing files directly.
- Streamlit's rerun model means state must be managed carefully; forms/buttons are used to avoid unintended side effects.
