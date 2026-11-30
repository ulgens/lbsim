from __future__ import annotations

import json
from pathlib import Path

from nicegui import ui
from sim import run_simulation

DATA_DIR = Path(__file__).parent / "data"
SERVERS_PATH = DATA_DIR / "servers.json"
REQUESTS_PATH = DATA_DIR / "requests.csv"
RUN_PATH = DATA_DIR / "run.jsonl"


def load_servers_doc() -> dict:
    return json.loads(SERVERS_PATH.read_text())


def save_servers_doc(doc: dict) -> None:
    SERVERS_PATH.write_text(json.dumps(doc, indent=2) + "\n")


def load_requests() -> list[dict]:
    lines = REQUESTS_PATH.read_text().splitlines()
    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        t, request_id, work_units, mem_mb = line.split(",")
        rows.append({
            "t": int(t),
            "request_id": request_id,
            "work_units": int(work_units),
            "mem_mb": int(mem_mb),
        })
    return rows


def load_trace() -> list[dict]:
    if not RUN_PATH.exists():
        return []
    return [json.loads(line) for line in RUN_PATH.read_text().splitlines() if line.strip()]


state = {
    "servers": load_servers_doc().get("servers", []),
    "summary": None,
    "trace": load_trace(),
    "requests": load_requests(),
}


def refresh_state() -> None:
    doc = load_servers_doc()
    state["servers"] = doc.get("servers", [])
    state["trace"] = load_trace()
    state["requests"] = load_requests()
    servers_table.rows = state["servers"]
    servers_table.update()
    requests_table.rows = state["requests"]
    requests_table.update()
    trace_table.rows = state["trace"]
    trace_table.update()
    render_kpis.refresh()
    render_summary.refresh()
    render_status.refresh()


def upsert_server(original_id: str | None, server_id: str, cpu: int, mem: int, rate: int) -> bool:
    server_id = (server_id or "").strip()
    if not server_id:
        ui.notify("Server ID is required", type="negative")
        return False

    doc = load_servers_doc()
    servers = doc.get("servers", [])
    ids = {s["id"] for s in servers}
    new_server = {
        "id": server_id,
        "cpu_units_per_tick": int(cpu),
        "mem_mb": int(mem),
        "rate_limit_per_sec": int(rate),
    }

    if original_id is None:
        if server_id in ids:
            ui.notify(f"Server '{server_id}' already exists", type="negative")
            return False
        servers.append(new_server)
        doc["servers"] = servers
        save_servers_doc(doc)
        ui.notify("Server added", type="positive")
        refresh_state()
        return True

    if original_id not in ids:
        ui.notify(f"Server '{original_id}' not found", type="negative")
        return False
    if server_id != original_id and server_id in ids:
        ui.notify(f"Server '{server_id}' already exists", type="negative")
        return False

    doc["servers"] = [new_server if s["id"] == original_id else s for s in servers]
    save_servers_doc(doc)
    ui.notify("Server updated", type="positive")
    refresh_state()
    return True


def delete_server(server_id: str) -> None:
    doc = load_servers_doc()
    servers = doc.get("servers", [])
    if not any(s["id"] == server_id for s in servers):
        ui.notify(f"Server '{server_id}' not found", type="negative")
        return
    doc["servers"] = [s for s in servers if s["id"] != server_id]
    save_servers_doc(doc)
    ui.notify(f"Deleted {server_id}", type="positive")
    refresh_state()


def open_server_dialog(server: dict | None = None) -> None:
    is_edit = server is not None
    original_id = server["id"] if server else None
    with ui.dialog() as dialog, ui.card().classes("w-[420px] max-w-full"):
        ui.label("Edit server" if is_edit else "Add server").classes("text-lg font-semibold")
        ui.label(
            "Update server capacity and limits." if is_edit else "Create a new server for future simulation runs."
        ).classes("text-sm text-gray-500 mb-2")
        server_id = ui.input("Server ID", value=server["id"] if server else "").classes("w-full")
        cpu = ui.number(
            "CPU units/tick",
            value=server["cpu_units_per_tick"] if server else 10,
            min=1,
            step=1,
        ).classes("w-full")
        mem = ui.number("Memory (MB)", value=server["mem_mb"] if server else 1024, min=1, step=1).classes("w-full")
        rate = ui.number(
            "Rate limit/sec",
            value=server["rate_limit_per_sec"] if server else 2,
            min=1,
            step=1,
        ).classes("w-full")

        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button("Cancel", on_click=dialog.close).props("flat")
            ui.button(
                "Save changes" if is_edit else "Create server",
                on_click=lambda: (
                    upsert_server(original_id, server_id.value, cpu.value, mem.value, rate.value) and dialog.close()
                ),
                color="primary",
            )
    dialog.open()


def confirm_delete(server: dict) -> None:
    with ui.dialog() as dialog, ui.card().classes("w-[420px] max-w-full"):
        ui.label("Delete server").classes("text-lg font-semibold")
        ui.label(f"Are you sure you want to delete '{server['id']}'? This affects future simulation runs.").classes(
            "text-sm text-gray-600"
        )
        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button("Cancel", on_click=dialog.close).props("flat")
            ui.button(
                "Delete",
                on_click=lambda: (delete_server(server["id"]), dialog.close()),
                color="red-6",
            )
    dialog.open()


def run_sim() -> None:
    result = run_simulation(DATA_DIR)
    state["summary"] = result["summary"]
    ui.notify("Simulation complete", type="positive")
    refresh_state()


ui.add_head_html(
    """
<style>
  body {
    background: linear-gradient(180deg, #f6f8fc 0%, #eef2f8 100%);
  }
  .dashboard-shell {
    max-width: 1400px;
    margin: 0 auto;
    padding: 20px;
  }
  .hero {
    background: linear-gradient(135deg, #1d4ed8 0%, #0f766e 100%);
    color: white;
    border-radius: 18px;
    padding: 24px 28px;
    box-shadow: 0 8px 24px rgba(29, 78, 216, 0.18);
  }
  .hero-title { font-size: 2rem; font-weight: 750; letter-spacing: -0.02em; line-height: 1.1; }
  .hero-sub { opacity: 0.92; margin-top: 8px; font-size: 0.96rem; }
  .status-pill {
    display: inline-block;
    margin-top: 14px;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(255,255,255,0.16);
    font-size: 0.78rem;
    font-weight: 600;
  }
  .card {
    background: #ffffff;
    border: 1px solid #e7ebf3;
    border-radius: 16px;
    padding: 18px;
    box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
  }
  .card-title { font-size: 1.05rem; font-weight: 700; color: #182230; }
  .card-sub { font-size: 0.88rem; color: #667085; margin-top: 2px; margin-bottom: 14px; }
  .kpi {
    background: #ffffff;
    border: 1px solid #e7ebf3;
    border-radius: 14px;
    padding: 14px 16px;
    box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    min-height: 92px;
  }
  .kpi-label { font-size: 0.82rem; color: #5f6b7a; font-weight: 600; }
  .kpi-value { font-size: 1.7rem; font-weight: 750; color: #182230; margin-top: 6px; line-height: 1.1; }
  .q-table__container { border-radius: 12px; border: 1px solid #e7ebf3; }
  .nicegui-content { padding: 0 !important; }
</style>
"""
)

ui.page_title("LBSim Dashboard")


@ui.refreshable
def render_status() -> None:
    label = "Latest trace available" if RUN_PATH.exists() else "No simulation run yet"
    ui.html(f'<div class="status-pill">{label}</div>', sanitize=False)


@ui.refreshable
def render_kpis() -> None:
    summary = state["summary"]
    items = [
        ("Servers", len(state["servers"])),
        ("Requests", len(state["requests"])),
        ("Started", summary["started"] if summary else "—"),
        ("Finished", summary["finished"] if summary else "—"),
        ("Dropped", summary["dropped"] if summary else "—"),
        ("Avg wait", summary["avg_wait"] if summary else "—"),
        ("P95 wait", summary["p95_wait"] if summary else "—"),
    ]
    with ui.element("div").classes("w-full grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-3"):
        for label, value in items:
            with ui.element("div").classes("kpi"):
                ui.label(label).classes("kpi-label")
                ui.label(str(value)).classes("kpi-value")


@ui.refreshable
def render_summary() -> None:
    summary = state["summary"]
    if not summary:
        ui.label("Run the simulation to populate dashboard metrics and charts.").classes("text-gray-500")
        return

    with ui.row().classes("w-full gap-3"):
        for label, value in [
            ("Max wait", summary["max_wait"]),
            ("Total events", len(state["trace"])),
            ("Status", "Ready"),
        ]:
            with ui.element("div").classes("kpi flex-1"):
                ui.label(label).classes("kpi-label")
                ui.label(str(value)).classes("kpi-value")

    ui.echart({
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 40, "right": 20, "top": 20, "bottom": 30},
        "xAxis": {"type": "category", "data": ["Started", "Finished", "Dropped"]},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "bar",
                "data": [
                    summary["started"],
                    summary["finished"],
                    summary["dropped"],
                ],
                "itemStyle": {"color": "#2563eb", "borderRadius": [6, 6, 0, 0]},
                "barWidth": "42%",
            }
        ],
    }).classes("w-full h-56")


with ui.element("div").classes("dashboard-shell w-full gap-4"):
    with ui.element("div").classes("hero w-full"):
        ui.label("Load Balancer Simulation Dashboard").classes("hero-title")
        ui.label("Monitor servers, run deterministic simulations, and inspect request lifecycle events.").classes(
            "hero-sub"
        )
        render_status()

    render_kpis()

    with ui.element("div").classes("w-full grid grid-cols-1 xl:grid-cols-3 gap-4"):
        with ui.element("div").classes("xl:col-span-2 flex flex-col gap-4"):
            with ui.element("div").classes("card"):
                with ui.row().classes("w-full justify-between items-start gap-3 mb-2"):
                    with ui.column().classes("gap-0"):
                        ui.label("Server Inventory").classes("card-title")
                        ui.label("Current server configuration used for the next simulation run.").classes(
                            "text-sm text-gray-500"
                        )
                    ui.button(
                        "Add server",
                        icon="add",
                        on_click=lambda: open_server_dialog(None),
                        color="primary",
                    ).props("unelevated")

                servers_table = ui.table(
                    columns=[
                        {
                            "name": "id",
                            "label": "ID",
                            "field": "id",
                            "sortable": True,
                            "align": "left",
                        },
                        {
                            "name": "cpu",
                            "label": "CPU/tick",
                            "field": "cpu_units_per_tick",
                            "sortable": True,
                        },
                        {
                            "name": "mem",
                            "label": "Mem MB",
                            "field": "mem_mb",
                            "sortable": True,
                        },
                        {
                            "name": "rate",
                            "label": "Rate/sec",
                            "field": "rate_limit_per_sec",
                            "sortable": True,
                        },
                        {
                            "name": "actions",
                            "label": "Actions",
                            "field": "actions",
                            "align": "right",
                        },
                    ],
                    rows=state["servers"],
                    row_key="id",
                ).classes("w-full")
                servers_table.add_slot(
                    "body-cell-actions",
                    """
                    <q-td :props="props">
                      <q-btn flat dense round icon="edit" color="primary" @click="() => $parent.$emit('edit', props.row)" />
                      <q-btn flat dense round icon="delete" color="negative" @click="() => $parent.$emit('delete', props.row)" />
                    </q-td>
                    """,
                )
                servers_table.on("edit", lambda e: open_server_dialog(e.args))
                servers_table.on("delete", lambda e: confirm_delete(e.args))

            with ui.element("div").classes("card"):
                ui.label("Trace Explorer").classes("card-title")
                ui.label("Inspect lifecycle events from the latest generated run.jsonl.").classes("card-sub")
                trace_table = ui.table(
                    columns=[
                        {"name": "t", "label": "t", "field": "t", "sortable": True},
                        {
                            "name": "event",
                            "label": "event",
                            "field": "event",
                            "sortable": True,
                            "align": "left",
                        },
                        {
                            "name": "request_id",
                            "label": "request_id",
                            "field": "request_id",
                            "align": "left",
                        },
                        {
                            "name": "server_id",
                            "label": "server_id",
                            "field": "server_id",
                            "align": "left",
                        },
                    ],
                    rows=state["trace"],
                    row_key="request_id",
                    pagination=12,
                ).classes("w-full")

        with ui.element("div").classes("flex flex-col gap-4"), ui.element("div").classes("card"):
            ui.label("Simulation Control").classes("card-title")
            ui.label("Run the demo simulation against current servers and sample requests.").classes("card-sub")
            ui.button("Run simulation", on_click=run_sim, color="primary").classes("w-full")
            ui.label(f"Input: {REQUESTS_PATH.name} • Output: {RUN_PATH.name}").classes("text-xs text-gray-500 mt-2")
            ui.separator().classes("my-3")
            render_summary()

    with ui.element("div").classes("card w-full"):
        ui.label("Request Workload").classes("card-title")
        ui.label("Read-only sample requests used by the demo simulation.").classes("card-sub")
        requests_table = ui.table(
            columns=[
                {"name": "t", "label": "t", "field": "t", "sortable": True},
                {
                    "name": "request_id",
                    "label": "request_id",
                    "field": "request_id",
                    "align": "left",
                },
                {"name": "work_units", "label": "work_units", "field": "work_units"},
                {"name": "mem_mb", "label": "mem_mb", "field": "mem_mb"},
            ],
            rows=state["requests"],
            row_key="request_id",
        ).classes("w-full")

ui.run(title="LBSim Dashboard", reload=False, port=8080, show=False)
