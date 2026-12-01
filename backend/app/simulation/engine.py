"""
Deterministic load-balancer simulation engine (fcfs-exclusive policy).
"""

from app.errors import InputError
from app.models import RequestSpec, RunEvent, RunSummary, Server, SimConfig
from app.simulation.models import RunningRequest


def _ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


class Simulator:
    """Simulates request scheduling using the fcfs-exclusive policy."""

    def run(
        self,
        servers: list[Server],
        requests: list[RequestSpec],
        config: SimConfig,
    ) -> list[RunEvent]:
        events: list[RunEvent] = []
        server_by_id = {server.id: server for server in servers}
        max_mem = max((server.mem_mb for server in servers), default=0)

        running: dict[str, RunningRequest] = {}
        queue: list[RequestSpec] = []
        arrivals = sorted(requests, key=lambda request: (request.t, request.request_id))
        arrival_idx = 0

        tick = 0
        while arrival_idx < len(arrivals) or queue or running:
            if tick > config.max_ticks:
                raise InputError(f"simulation exceeded max_ticks={config.max_ticks}")

            # 1. Arrivals
            arriving: list[RequestSpec] = []
            while arrival_idx < len(arrivals) and arrivals[arrival_idx].t == tick:
                arriving.append(arrivals[arrival_idx])
                arrival_idx += 1
            for request in arriving:
                events.append(RunEvent(t=tick, event="REQUEST_ARRIVED", request_id=request.request_id))

            # 2. Drops (infeasible requests never queue)
            for request in arriving:
                if request.mem_mb > max_mem:
                    events.append(RunEvent(t=tick, event="REQUEST_DROPPED", request_id=request.request_id))
                else:
                    queue.append(request)

            # 3. Completions (fcfs-exclusive: a running request finishes at finish_t)
            for server_id in sorted(server_by_id):
                current = running.get(server_id)
                if current is not None and current.finish_t == tick:
                    events.append(
                        RunEvent(
                            t=tick,
                            event="REQUEST_FINISHED",
                            request_id=current.request_id,
                            server_id=server_id,
                        )
                    )
                    del running[server_id]

            # 4. Scheduling
            starts_this_tick: dict[str, int] = {}
            still_queued: list[RequestSpec] = []
            for request in queue:
                server_id = self._select_server(request, server_by_id, running, starts_this_tick)
                if server_id is None:
                    still_queued.append(request)
                    continue
                server = server_by_id[server_id]
                finish_t = tick + _ceil_div(request.work_units, server.cpu_units_per_tick)
                running[server_id] = RunningRequest(request_id=request.request_id, finish_t=finish_t)
                starts_this_tick[server_id] = starts_this_tick.get(server_id, 0) + 1
                events.append(
                    RunEvent(
                        t=tick,
                        event="REQUEST_STARTED",
                        request_id=request.request_id,
                        server_id=server_id,
                    )
                )
            queue = still_queued

            tick += 1

        return events

    @staticmethod
    def _select_server(
        request: RequestSpec,
        server_by_id: dict[str, Server],
        running: dict[str, RunningRequest],
        starts_this_tick: dict[str, int],
    ) -> str | None:
        """Return the smallest-id free server that can start `request`, or None."""
        for server_id in sorted(server_by_id):
            server = server_by_id[server_id]
            if server_id in running:
                continue
            if request.mem_mb > server.mem_mb:
                continue
            if starts_this_tick.get(server_id, 0) >= server.rate_limit_per_sec:
                continue
            return server_id
        return None


def summarize(events: list[RunEvent]) -> RunSummary:
    """Compute the run summary from emitted events."""
    return RunSummary(
        total_requests=sum(1 for event in events if event.event == "REQUEST_ARRIVED"),
        started=sum(1 for event in events if event.event == "REQUEST_STARTED"),
        finished=sum(1 for event in events if event.event == "REQUEST_FINISHED"),
        dropped=sum(1 for event in events if event.event == "REQUEST_DROPPED"),
    )
