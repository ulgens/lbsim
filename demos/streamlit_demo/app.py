from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st
from sim import run_simulation

DATA_DIR = Path(__file__).parent / "data"
SERVERS_PATH = DATA_DIR / "servers.json"
REQUESTS_PATH = DATA_DIR / "requests.csv"
RUN_PATH = DATA_DIR / "run.jsonl"

st.set_page_config(
    page_title="LBSim Dashboard",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #f6f8fc 0%, #eef2f8 100%);
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1400px;
    }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e7ebf3;
        padding: 1rem 1rem 0.75rem 1rem;
        border-radius: 14px;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    }
    [data-testid="stMetricLabel"] p {
        font-size: 0.85rem;
        color: #5f6b7a;
        font-weight: 600;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.7rem;
        color: #182230;
    }
    .dashboard-card {
        background: #ffffff;
        border: 1px solid #e7ebf3;
        border-radius: 16px;
        padding: 1.1rem 1.2rem;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
        margin-bottom: 1rem;
    }
    .card-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #182230;
        margin-bottom: 0.15rem;
    }
    .card-subtitle {
        font-size: 0.88rem;
        color: #667085;
        margin-bottom: 0.9rem;
    }
    .hero {
        background: linear-gradient(135deg, #1d4ed8 0%, #0f766e 100%);
        color: white;
        padding: 1.35rem 1.5rem;
        border-radius: 18px;
        margin-bottom: 1rem;
        box-shadow: 0 8px 24px rgba(29, 78, 216, 0.18);
    }
    .hero h1 {
        margin: 0;
        font-size: 2rem;
        font-weight: 750;
        letter-spacing: -0.02em;
    }
    .hero p {
        margin: 0.35rem 0 0 0;
        color: rgba(255,255,255,0.9);
        font-size: 0.96rem;
    }
    .status-pill {
        display: inline-block;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        background: rgba(255,255,255,0.16);
        font-size: 0.78rem;
        font-weight: 600;
        margin-top: 0.8rem;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #e7ebf3;
        border-radius: 12px;
        overflow: hidden;
    }
    .stButton > button[kind="primary"], .stButton > button {
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_servers() -> dict:
    return json.loads(SERVERS_PATH.read_text())


def save_servers(data: dict) -> None:
    SERVERS_PATH.write_text(json.dumps(data, indent=2) + "\n")


def load_requests_df() -> pd.DataFrame:
    return pd.read_csv(REQUESTS_PATH)


def load_trace_df() -> pd.DataFrame:
    if not RUN_PATH.exists():
        return pd.DataFrame(columns=["t", "event", "request_id", "server_id"])
    rows = [json.loads(line) for line in RUN_PATH.read_text().splitlines() if line.strip()]
    df = pd.DataFrame(rows)
    for col in ["t", "event", "request_id", "server_id"]:
        if col not in df.columns:
            df[col] = None
    return df[["t", "event", "request_id", "server_id"]]


def get_selected_server(servers: list[dict], selection_state) -> dict | None:
    rows = getattr(selection_state, "selection", {}).get("rows", []) if selection_state else []
    if not rows:
        return None
    idx = rows[0]
    if 0 <= idx < len(servers):
        return servers[idx]
    return None


@st.dialog("Server details")
def server_dialog(*, mode: str, servers: list[dict], tick_seconds: int, server: dict | None = None) -> None:
    is_edit = mode == "edit"
    current = server or {}
    with st.form("server_dialog_form", clear_on_submit=False):
        server_id = st.text_input("Server ID", value=current.get("id", ""))
        cpu = st.number_input(
            "CPU units/tick",
            min_value=1,
            value=int(current.get("cpu_units_per_tick", 10)),
            step=1,
        )
        mem = st.number_input("Memory (MB)", min_value=1, value=int(current.get("mem_mb", 1024)), step=1)
        rate = st.number_input(
            "Rate limit/sec",
            min_value=1,
            value=int(current.get("rate_limit_per_sec", 2)),
            step=1,
        )
        c1, c2 = st.columns(2)
        save = c1.form_submit_button(
            "Save changes" if is_edit else "Create server",
            type="primary",
            use_container_width=True,
        )
        cancel = c2.form_submit_button("Cancel", use_container_width=True)

        if cancel:
            st.rerun()

        if save:
            sid = server_id.strip()
            if not sid:
                st.error("Server ID is required.")
                return

            ids = {s["id"] for s in servers}
            original_id = current.get("id")
            if not is_edit and sid in ids:
                st.error(f"Server '{sid}' already exists.")
                return
            if is_edit and original_id not in ids:
                st.error(f"Server '{original_id}' not found.")
                return
            if is_edit and sid != original_id and sid in ids:
                st.error(f"Server '{sid}' already exists.")
                return

            new_server = {
                "id": sid,
                "cpu_units_per_tick": int(cpu),
                "mem_mb": int(mem),
                "rate_limit_per_sec": int(rate),
            }
            if is_edit:
                updated = [new_server if s["id"] == original_id else s for s in servers]
            else:
                updated = [*servers, new_server]
            save_servers({"tick_seconds": tick_seconds, "servers": updated})
            st.session_state["flash_success"] = f"Server '{sid}' {'updated' if is_edit else 'created'}."
            st.rerun()


@st.dialog("Delete server")
def delete_dialog(*, servers: list[dict], tick_seconds: int, server: dict) -> None:
    st.write(f"Are you sure you want to delete **{server['id']}**? This affects future simulation runs.")
    c1, c2 = st.columns(2)
    if c1.button("Delete", type="primary", use_container_width=True):
        updated = [s for s in servers if s["id"] != server["id"]]
        save_servers({"tick_seconds": tick_seconds, "servers": updated})
        st.session_state["flash_success"] = f"Server '{server['id']}' deleted."
        st.rerun()
    if c2.button("Cancel", use_container_width=True):
        st.rerun()


servers_doc = load_servers()
servers = servers_doc.get("servers", [])
tick_seconds = servers_doc.get("tick_seconds", 1)
requests_df = load_requests_df()
trace_df = load_trace_df()

last_run = RUN_PATH.exists()
st.markdown(
    f"""
    <div class="hero">
      <h1>Load Balancer Simulation Dashboard</h1>
      <p>Monitor servers, run deterministic simulations, and inspect request lifecycle events.</p>
      <div class="status-pill">{"Latest trace available" if last_run else "No simulation run yet"}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if msg := st.session_state.pop("flash_success", None):
    st.success(msg)

summary = st.session_state.get("last_summary")
k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
k1.metric("Servers", len(servers))
k2.metric("Requests", len(requests_df))
k3.metric("Started", summary["started"] if summary else "—")
k4.metric("Finished", summary["finished"] if summary else "—")
k5.metric("Dropped", summary["dropped"] if summary else "—")
k6.metric("Avg wait", summary["avg_wait"] if summary else "—")
k7.metric("P95 wait", summary["p95_wait"] if summary else "—")

left, right = st.columns([1.45, 1], gap="large")

with left:
    st.markdown(
        '<div class="dashboard-card"><div class="card-title">Server Inventory</div><div class="card-subtitle">Select a row to edit or delete. Use Add server to create a new one.</div>',
        unsafe_allow_html=True,
    )
    action_cols = st.columns([1, 1, 1, 3])
    add_clicked = action_cols[0].button("Add server", type="primary", use_container_width=True)

    server_df = pd.DataFrame(servers)
    if not server_df.empty:
        server_df = server_df[["id", "cpu_units_per_tick", "mem_mb", "rate_limit_per_sec"]]
    selection_state = st.dataframe(
        server_df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="server_table",
    )
    selected_server = get_selected_server(servers, selection_state)

    edit_clicked = action_cols[1].button("Edit selected", disabled=selected_server is None, use_container_width=True)
    delete_clicked = action_cols[2].button(
        "Delete selected", disabled=selected_server is None, use_container_width=True
    )
    if selected_server:
        action_cols[3].caption(f"Selected: `{selected_server['id']}`")
    else:
        action_cols[3].caption("Select a row to enable edit/delete actions.")

    if add_clicked:
        server_dialog(mode="add", servers=servers, tick_seconds=tick_seconds)
    if edit_clicked and selected_server:
        server_dialog(
            mode="edit",
            servers=servers,
            tick_seconds=tick_seconds,
            server=selected_server,
        )
    if delete_clicked and selected_server:
        delete_dialog(servers=servers, tick_seconds=tick_seconds, server=selected_server)

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(
        '<div class="dashboard-card"><div class="card-title">Trace Explorer</div><div class="card-subtitle">Inspect lifecycle events from the latest generated <code>run.jsonl</code>.</div>',
        unsafe_allow_html=True,
    )
    if trace_df.empty:
        st.info("No trace yet. Run a simulation to generate events.")
    else:
        f1, f2, f3 = st.columns(3)
        event_filter = f1.multiselect("Event type", sorted(trace_df["event"].dropna().unique().tolist()))
        req_filter = f2.text_input("Request ID contains")
        server_filter = f3.text_input("Server ID contains")
        filtered = trace_df.copy()
        if event_filter:
            filtered = filtered[filtered["event"].isin(event_filter)]
        if req_filter:
            filtered = filtered[filtered["request_id"].astype(str).str.contains(req_filter, case=False, na=False)]
        if server_filter:
            filtered = filtered[filtered["server_id"].astype(str).str.contains(server_filter, case=False, na=False)]
        st.dataframe(filtered, use_container_width=True, hide_index=True, height=360)
        st.download_button("Download run.jsonl", RUN_PATH.read_bytes(), file_name="run.jsonl")
    st.markdown("</div>", unsafe_allow_html=True)

with right:
    st.markdown(
        '<div class="dashboard-card"><div class="card-title">Simulation Control</div><div class="card-subtitle">Run the demo simulation against current servers and sample requests.</div>',
        unsafe_allow_html=True,
    )
    run_col, info_col = st.columns([1, 1.4])
    with run_col:
        if st.button("Run simulation", type="primary", use_container_width=True):
            result = run_simulation(DATA_DIR)
            st.session_state["last_summary"] = result["summary"]
            st.session_state["flash_success"] = "Simulation complete."
            st.rerun()
    with info_col:
        st.caption(f"Input: `{REQUESTS_PATH.name}`  •  Output: `{RUN_PATH.name}`")

    if summary:
        m1, m2, m3 = st.columns(3)
        m1.metric("Max wait", summary["max_wait"])
        m2.metric("Total events", len(trace_df))
        m3.metric("Status", "Ready")
        chart_df = pd.DataFrame({
            "Status": ["Started", "Finished", "Dropped"],
            "Count": [summary["started"], summary["finished"], summary["dropped"]],
        }).set_index("Status")
        st.bar_chart(chart_df, height=220)
    else:
        st.info("Run the simulation to populate dashboard metrics and charts.")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(
        '<div class="dashboard-card"><div class="card-title">Request Workload</div><div class="card-subtitle">Read-only sample requests used by the demo simulation.</div>',
        unsafe_allow_html=True,
    )
    st.dataframe(requests_df, use_container_width=True, hide_index=True, height=260)
    st.markdown("</div>", unsafe_allow_html=True)
