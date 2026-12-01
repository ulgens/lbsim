import { useCallback, useEffect, useMemo, useState } from "react";
import { Stack, Text, useComputedColorScheme } from "@mantine/core";

import { api } from "../api";
import { assignQueueRows, buildResourceUsage, buildTimeline } from "../timeline";
import { ResourcesPanel } from "./ResourcesPanel";
import type { RequestSpec, RunEvent, RunMeta, Server } from "../types";

interface Props {
  latestRun: RunMeta | null;
  servers: Server[];
}

const TICK_WIDTH = 56;
const LANE_HEIGHT = 32;
const BAR_HEIGHT = 20;
const MARGIN_LEFT = 110;
const MARGIN_TOP = 28;
const MARGIN_RIGHT = 24;

// A palette cycled per request so each request gets a distinct color.
const REQUEST_COLORS = [
  "#4c6ef5",
  "#12b886",
  "#fd7e14",
  "#ae3ec9",
  "#15aabf",
  "#e64980",
  "#94d82d",
  "#ffa94d",
  "#748ffc",
  "#63e6be",
  "#f03e3e",
  "#b197fc",
];

export function TimelineView({ latestRun, servers }: Props) {
  const colorScheme = useComputedColorScheme("light");
  const dark = colorScheme === "dark";

  const [events, setEvents] = useState<RunEvent[]>([]);
  const [specs, setSpecs] = useState<RequestSpec[]>([]);
  const [selectedTick, setSelectedTick] = useState(0);
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      if (!latestRun) {
        setEvents([]);
        return;
      }
      try {
        const data = await api.getEvents(1000, 0);
        if (!cancelled) setEvents(data.items);
      } catch {
        if (!cancelled) setEvents([]);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [latestRun]);

  useEffect(() => {
    let cancelled = false;
    api
      .listRequests()
      .then((data) => {
        if (!cancelled) setSpecs(data);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const timeline = useMemo(() => buildTimeline(events), [events]);
  const queue = useMemo(() => assignQueueRows(timeline.requests), [timeline.requests]);
  const specByRequest = useMemo(
    () => new Map(specs.map((spec) => [spec.request_id, spec])),
    [specs],
  );
  const usage = useMemo(
    () => buildResourceUsage(timeline, specByRequest, servers, selectedTick),
    [timeline, specByRequest, servers, selectedTick],
  );

  const gridColor = dark ? "#373a40" : "#e9ecef";
  const textColor = dark ? "#ced4da" : "#495057";
  const mutedText = dark ? "#868e96" : "#adb5bd";

  // Layout: the shared queue lane (one row per concurrent waiter), then one
  // "active" lane per server, then the dropped lane.
  const queueDepth = Math.max(1, queue.depth);
  const serverStart = MARGIN_TOP + queueDepth * LANE_HEIGHT;
  const queueRowY = (row: number) => MARGIN_TOP + row * LANE_HEIGHT;
  const serverLaneY = (index: number) => serverStart + index * LANE_HEIGHT;
  const droppedLaneY = serverStart + timeline.servers.length * LANE_HEIGHT;

  const width = MARGIN_LEFT + (timeline.max_t + 1) * TICK_WIDTH + MARGIN_RIGHT;
  const height = droppedLaneY + LANE_HEIGHT + MARGIN_RIGHT;

  const tickAtClientX = useCallback(
    (clientX: number, svg: SVGSVGElement): number | null => {
      const rect = svg.getBoundingClientRect();
      if (rect.width === 0) return null;
      const svgX = ((clientX - rect.left) / rect.width) * width;
      const tick = Math.round((svgX - MARGIN_LEFT) / TICK_WIDTH);
      return Math.max(0, Math.min(timeline.max_t, tick));
    },
    [width, timeline.max_t],
  );

  const handlePointerDown = useCallback(
    (event: React.PointerEvent<SVGSVGElement>) => {
      event.currentTarget.setPointerCapture(event.pointerId);
      setDragging(true);
      const tick = tickAtClientX(event.clientX, event.currentTarget);
      if (tick !== null) setSelectedTick(tick);
    },
    [tickAtClientX],
  );

  const handlePointerMove = useCallback(
    (event: React.PointerEvent<SVGSVGElement>) => {
      if (!dragging) return;
      const tick = tickAtClientX(event.clientX, event.currentTarget);
      if (tick !== null) setSelectedTick(tick);
    },
    [dragging, tickAtClientX],
  );

  const handlePointerUp = useCallback(() => {
    setDragging(false);
  }, []);

  return (
    <Stack gap="xs">
      <Text fw={600} size="lg">
        Timeline
      </Text>

      {!latestRun || timeline.requests.length === 0 ? (
        <Text c="dimmed">Run a simulation to see the timeline.</Text>
      ) : (
        <svg
          role="img"
          aria-label="Gantt timeline of the latest run"
          width="100%"
          viewBox={`0 0 ${width} ${height}`}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
          style={{
            display: "block",
            aspectRatio: `${width} / ${height}`,
            overflow: "visible",
            cursor: "crosshair",
            touchAction: "none",
          }}
        >
          {/* Tick grid + labels */}
          {Array.from({ length: timeline.max_t + 1 }, (_, tick) => {
            const x = MARGIN_LEFT + tick * TICK_WIDTH;
            return (
              <g key={tick}>
                <line x1={x} y1={MARGIN_TOP} x2={x} y2={height - MARGIN_RIGHT} stroke={gridColor} strokeWidth={1} />
                <text x={x} y={MARGIN_TOP - 10} fontSize={11} fill={textColor} textAnchor="middle">
                  {tick}
                </text>
              </g>
            );
          })}

          {/* Queue lane (the load balancer's pool) */}
          <text x={MARGIN_LEFT - 8} y={MARGIN_TOP + BAR_HEIGHT / 2 + 4} fontSize={12} fontWeight={600} fill={textColor} textAnchor="end">
            queue
          </text>
          <line x1={MARGIN_LEFT} y1={serverStart} x2={width - MARGIN_RIGHT} y2={serverStart} stroke={gridColor} strokeWidth={1} />

          {/* Server active lanes */}
          {timeline.servers.map((serverId, index) => {
            const y = serverLaneY(index);
            return (
              <g key={serverId}>
                <text x={MARGIN_LEFT - 8} y={y + BAR_HEIGHT / 2 + 4} fontSize={12} fontWeight={600} fill={textColor} textAnchor="end">
                  {serverId}
                </text>
                <line x1={MARGIN_LEFT} y1={y + LANE_HEIGHT} x2={width - MARGIN_RIGHT} y2={y + LANE_HEIGHT} stroke={gridColor} strokeWidth={1} />
              </g>
            );
          })}

          {/* Dropped lane */}
          <text x={MARGIN_LEFT - 8} y={droppedLaneY + BAR_HEIGHT / 2 + 4} fontSize={12} fill={mutedText} textAnchor="end">
            dropped
          </text>

          {/* Waiting requests (in the queue lane) and executions (in active lanes) */}
          {timeline.requests.map((request, index) => {
            const spec = specByRequest.get(request.request_id);
            const specText = spec ? ` · ${spec.work_units} work units · ${spec.mem_mb} MB` : "";

            if (request.dropped) {
              const cx = MARGIN_LEFT + request.arrival_t * TICK_WIDTH + TICK_WIDTH / 2;
              const cy = droppedLaneY + BAR_HEIGHT / 2;
              return (
                <g key={request.request_id}>
                  <circle cx={cx} cy={cy} r={5} fill="#e03131">
                    <title>{`${request.request_id} (dropped at t=${request.arrival_t})${specText}`}</title>
                  </circle>
                  <text x={cx} y={cy + 15} fontSize={10} fill={textColor} textAnchor="middle">
                    {request.request_id}
                  </text>
                </g>
              );
            }

            if (request.start_t === null || request.finish_t === null || request.server_id === null) {
              return null;
            }

            const color = REQUEST_COLORS[index % REQUEST_COLORS.length];
            const arrivalX = MARGIN_LEFT + request.arrival_t * TICK_WIDTH;
            const startX = MARGIN_LEFT + request.start_t * TICK_WIDTH;
            const finishX = MARGIN_LEFT + request.finish_t * TICK_WIDTH;
            const wait = request.start_t - request.arrival_t;
            const waitWidth = startX - arrivalX;
            const barWidth = finishX - startX;

            const serverIndex = timeline.servers.indexOf(request.server_id);
            const activeY = serverLaneY(serverIndex);

            return (
              <g key={request.request_id}>
                {wait > 0 && (
                  <>
                    <rect
                      x={arrivalX}
                      y={queueRowY(queue.rows.get(request.request_id) ?? 0)}
                      width={waitWidth}
                      height={BAR_HEIGHT}
                      fill={color}
                      fillOpacity={0.35}
                      rx={3}
                    >
                      <title>{`${request.request_id} waiting ${wait} tick(s) in the queue${specText}`}</title>
                    </rect>
                    {waitWidth >= 30 && (
                      <text
                        x={arrivalX + 6}
                        y={queueRowY(queue.rows.get(request.request_id) ?? 0) + BAR_HEIGHT / 2 + 4}
                        fontSize={11}
                        fontWeight={600}
                        fill={textColor}
                      >
                        {request.request_id}
                      </text>
                    )}
                  </>
                )}
                <rect x={startX} y={activeY} width={barWidth} height={BAR_HEIGHT} fill={color} rx={3}>
                  <title>{`${request.request_id} on ${request.server_id} [${request.start_t}, ${request.finish_t})${specText}`}</title>
                </rect>
                {barWidth >= 30 && (
                  <text x={startX + 6} y={activeY + BAR_HEIGHT / 2 + 4} fontSize={11} fontWeight={600} fill="#ffffff">
                    {request.request_id}
                  </text>
                )}
              </g>
            );
          })}

          {/* Selected-tick marker */}
          <line
            x1={MARGIN_LEFT + selectedTick * TICK_WIDTH}
            y1={MARGIN_TOP}
            x2={MARGIN_LEFT + selectedTick * TICK_WIDTH}
            y2={height - MARGIN_RIGHT}
            stroke="#f03e3e"
            strokeWidth={2}
            strokeDasharray="6 4"
            pointerEvents="none"
          />
        </svg>
      )}

      {latestRun && timeline.requests.length > 0 && (
        <>
          {/* Tick selector aligned to the timeline's coordinate system, so its
              marks sit directly under the tick gridlines above. */}
          <svg
            role="img"
            aria-label="Timeline tick selector"
            width="100%"
            viewBox={`0 0 ${width} 26`}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            style={{
              display: "block",
              cursor: "ew-resize",
              overflow: "visible",
              touchAction: "none",
            }}
          >
            {Array.from({ length: timeline.max_t + 1 }, (_, tick) => {
              const x = MARGIN_LEFT + tick * TICK_WIDTH;
              const selected = tick === selectedTick;
              return (
                <g key={tick}>
                  {selected && (
                    <rect
                      x={x - TICK_WIDTH / 2}
                      y={0}
                      width={TICK_WIDTH}
                      height={26}
                      fill="#f03e3e"
                      opacity={0.18}
                      rx={4}
                      pointerEvents="none"
                    />
                  )}
                  <line
                    x1={x}
                    y1={2}
                    x2={x}
                    y2={selected ? 13 : 10}
                    stroke={selected ? "#f03e3e" : textColor}
                    strokeWidth={selected ? 2 : 1}
                    pointerEvents="none"
                  />
                  <text
                    x={x}
                    y={23}
                    fontSize={10}
                    fill={textColor}
                    fontWeight={selected ? 700 : 400}
                    textAnchor="middle"
                    pointerEvents="none"
                  >
                    {tick}
                  </text>
                </g>
              );
            })}
          </svg>

          <ResourcesPanel tick={selectedTick} usage={usage} />
        </>
      )}
    </Stack>
  );
}
