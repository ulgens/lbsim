"""
Deterministic load-balancer simulation engine (FIFO queue + concurrent, even-CPU-split execution).

A server may run up to `min(cpu_units_per_tick, rate_limit_per_sec)` requests
concurrently (the concurrency limit), splitting its CPU evenly so every running
request gets at least one unit per tick.
"""

from app.errors import InputError
from app.models import RequestSpec, RunEvent, RunSummary, Server, SimConfig
from app.simulation.models import RunningRequest


class Simulator:
    """Simulates request scheduling with a FIFO queue and concurrent execution."""

    def run(
        self,
        servers: list[Server],
        requests: list[RequestSpec],
        config: SimConfig,
    ) -> list[RunEvent]:
        events: list[RunEvent] = []
        server_by_id = {server.id: server for server in servers}
        max_mem = max((server.mem_mb for server in servers), default=0)

        # At most one list per server; each holds the requests currently running there.
        running: dict[str, list[RunningRequest]] = {server_id: [] for server_id in server_by_id}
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

            # 3. Completions — requests whose remaining work hit zero finish now.
            for server_id in sorted(server_by_id):
                finished: list[RunningRequest] = []
                still: list[RunningRequest] = []
                for rr in running[server_id]:
                    (finished if rr.remaining_work <= 0 else still).append(rr)
                for rr in sorted(finished, key=lambda rr: (rr.start_t, rr.request_id)):
                    events.append(
                        RunEvent(
                            t=tick,
                            event="REQUEST_FINISHED",
                            request_id=rr.request_id,
                            server_id=server_id,
                        )
                    )
                running[server_id] = still

            # 4. Scheduling — start queued requests on servers with free capacity.
            starts_this_tick: dict[str, int] = {}
            reserved_mem = {server_id: sum(rr.mem_mb for rr in running[server_id]) for server_id in server_by_id}
            still_queued: list[RequestSpec] = []
            for request in queue:
                server_id = self._select_server(request, server_by_id, running, reserved_mem, starts_this_tick)
                if server_id is None:
                    still_queued.append(request)
                    continue
                running[server_id].append(
                    RunningRequest(
                        request_id=request.request_id,
                        start_t=tick,
                        mem_mb=request.mem_mb,
                        remaining_work=request.work_units,
                    )
                )
                starts_this_tick[server_id] = starts_this_tick.get(server_id, 0) + 1
                reserved_mem[server_id] += request.mem_mb
                events.append(
                    RunEvent(
                        t=tick,
                        event="REQUEST_STARTED",
                        request_id=request.request_id,
                        server_id=server_id,
                    )
                )
            queue = still_queued

            # 5. CPU allocation — each server splits its cpu evenly across its running requests.
            for server_id in sorted(server_by_id):
                self._allocate_cpu(running[server_id], server_by_id[server_id].cpu_units_per_tick)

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
        """Return the smallest-id server that can start `request`, or None.

        A server can start a request when it has not reached its concurrency
        limit — at most `min(cpu_units_per_tick, rate_limit_per_sec)` running
        requests (bounded by both the CPU even-split and the rate limit) — the
        request's memory still fits in remaining memory, and the server has not
        exhausted its per-tick start rate.
        """
        for server_id in sorted(server_by_id):
            server = server_by_id[server_id]
            if len(running[server_id]) >= min(server.cpu_units_per_tick, server.rate_limit_per_sec):
                continue
            if reserved_mem[server_id] + request.mem_mb > server.mem_mb:
                continue
            if starts_this_tick.get(server_id, 0) >= server.rate_limit_per_sec:
                continue
            return server_id
        return None

    @staticmethod
    def _allocate_cpu(running: list[RunningRequest], cpu_units: int) -> None:
        """Split `cpu_units` evenly across `running` requests, in integer units.

        The engine never starts more than `min(cpu_units_per_tick, rate_limit_per_sec)`
        requests on a server, so the running count never exceeds `cpu_units` and
        each running request gets at least one unit. Any indivisible remainder
        is given one extra unit to the earliest-started requests (tie-broken by
        id), so the total allocated equals `cpu_units` exactly.
        """
        n = len(running)
        if n == 0:
            return
        running.sort(key=lambda rr: (rr.start_t, rr.request_id))
        base, remainder = divmod(cpu_units, n)
        for i, rr in enumerate(running):
            rr.remaining_work -= base + (1 if i < remainder else 0)


def summarize(events: list[RunEvent]) -> RunSummary:
    """Compute the run summary from emitted events."""
    return RunSummary(
        total_requests=sum(1 for event in events if event.event == "REQUEST_ARRIVED"),
        started=sum(1 for event in events if event.event == "REQUEST_STARTED"),
        finished=sum(1 for event in events if event.event == "REQUEST_FINISHED"),
        dropped=sum(1 for event in events if event.event == "REQUEST_DROPPED"),
    )
