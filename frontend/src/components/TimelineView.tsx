import { useEffect, useState } from "react";
import { Stack, Text } from "@mantine/core";

import { api } from "../api";
import { TimelineChart } from "./TimelineChart";
import type { RequestSpec, RunEvent, RunMeta, Server } from "../types";

interface Props {
  latestRun: RunMeta | null;
  servers: Server[];
}

export function TimelineView({ latestRun, servers }: Props) {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [specs, setSpecs] = useState<RequestSpec[]>([]);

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

  return (
    <Stack gap="xs">
      <Text fw={600} size="lg">
        Timeline
      </Text>

      {!latestRun ? (
        <Text c="dimmed">Run a simulation to see the timeline.</Text>
      ) : (
        <TimelineChart events={events} specs={specs} servers={servers} />
      )}
    </Stack>
  );
}
