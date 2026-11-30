"""
Deterministic load-balancer simulation engine (concurrent, even CPU split).
"""

from app.errors import InputError
from app.models import RequestSpec, RunEvent, RunSummary, Server, SimConfig
from app.simulation.models import RunningRequest


class Simulator:
    """Simulates request scheduling with concurrent execution and even CPU split."""

    def run(
        self,
        servers: list[Server],
        requests: list[RequestSpec],
        config: SimConfig,
    ) -> list[RunEvent]:
        events: list[RunEvent] = []
        server_by_id = {server.id: server for server in servers}
        max_mem = max((server.mem_mb for server in servers), default=0)

        running: dict[str, list[RunningRequest]] = {server_id: [] for server_id in server_by_id}
        reserved_mem: dict[str, int] = {server_id: 0 for server_id in server_by_id}
        queue: list[RequestSpec] = []
        arrivals = sorted(requests, key=lambda request: (request.t, request.request_id))
        arrival_idx = 0

        tick = 0
        while arrival_idx < len(arrivals) or queue or any(running.values()):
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

            # 3. Completions (remaining work <= 0)
            for server_id in sorted(server_by_id):
                still_running: list[RunningRequest] = []
                for current in sorted(running[server_id], key=lambda r: r.request_id):
                    if current.remaining_work <= 0:
                        events.append(
                            RunEvent(
                                t=tick,
                                event="REQUEST_FINISHED",
                                request_id=current.request_id,
                                server_id=server_id,
                            )
                        )
                        reserved_mem[server_id] -= current.mem_mb
                    else:
                        still_running.append(current)
                running[server_id] = still_running

            # 4. Scheduling
            starts_this_tick: dict[str, int] = {}
            still_queued: list[RequestSpec] = []
            for request in queue:
                server_id = self._select_server(request, server_by_id, running, reserved_mem, starts_this_tick)
                if server_id is None:
                    still_queued.append(request)
                    continue
                running[server_id].append(
                    RunningRequest(
                        request_id=request.request_id,
                        remaining_work=request.work_units,
                        mem_mb=request.mem_mb,
                    )
                )
                reserved_mem[server_id] += request.mem_mb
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

            # 5. CPU allocation (even split, integer floor)
            for server_id in sorted(server_by_id):
                count = len(running[server_id])
                if count == 0:
                    continue
                share = server_by_id[server_id].cpu_units_per_tick // count
                for current in sorted(running[server_id], key=lambda r: r.request_id):
                    current.remaining_work -= share

            tick += 1

        return events

    @staticmethod
    def _select_server(
        request: RequestSpec,
        server_by_id: dict[str, Server],
        running: dict[str, list[RunningRequest]],
        reserved_mem: dict[str, int],
        starts_this_tick: dict[str, int],
    ) -> str | None:
        """Return the least-loaded (then smallest-id) server that can start `request`."""
        best_id: str | None = None
        best_key: tuple[int, str] | None = None
        for server_id in sorted(server_by_id):
            server = server_by_id[server_id]
            if reserved_mem[server_id] + request.mem_mb > server.mem_mb:
                continue
            if starts_this_tick.get(server_id, 0) >= server.rate_limit_per_sec:
                continue
            key = (len(running[server_id]), server_id)
            if best_key is None or key < best_key:
                best_key = key
                best_id = server_id
        return best_id


def summarize(events: list[RunEvent]) -> RunSummary:
    """Compute the run summary from emitted events."""
    return RunSummary(
        total_requests=sum(1 for event in events if event.event == "REQUEST_ARRIVED"),
        started=sum(1 for event in events if event.event == "REQUEST_STARTED"),
        finished=sum(1 for event in events if event.event == "REQUEST_FINISHED"),
        dropped=sum(1 for event in events if event.event == "REQUEST_DROPPED"),
    )
