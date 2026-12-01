import { useCallback, useEffect, useState } from "react";
import {
  Anchor,
  Button,
  Card,
  Group,
  Pagination,
  Stack,
  Table,
  Text,
  Title,
} from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { IconDownload, IconEye } from "@tabler/icons-react";

import { api, errorMessage } from "../api";
import { TimelineChart } from "./TimelineChart";
import type { RequestSpec, RunEvent, RunRecord, Server } from "../types";

const PAGE_SIZE = 25;

interface Props {
  selectedRunId: string | null;
  onSelectRun: (id: string) => void;
}

export function HistoryView({ selectedRunId, onSelectRun }: Props) {
  const [runs, setRuns] = useState<RunRecord[]>([]);
  const [loading, setLoading] = useState(true);

  const [events, setEvents] = useState<RunEvent[]>([]);
  const [servers, setServers] = useState<Server[]>([]);
  const [specs, setSpecs] = useState<RequestSpec[]>([]);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [page, setPage] = useState(1);

  const loadRuns = useCallback(async () => {
    setLoading(true);
    try {
      setRuns(await api.listRuns());
    } catch (error) {
      notifications.show({
        title: "Failed to load history",
        message: errorMessage(error),
        color: "red",
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRuns();
  }, [loadRuns]);

  useEffect(() => {
    setPage(1);
  }, [selectedRunId]);

  useEffect(() => {
    if (!selectedRunId) {
      setEvents([]);
      setServers([]);
      setSpecs([]);
      return;
    }
    let cancelled = false;
    setEventsLoading(true);
    Promise.all([
      api.getRunEventsAll(selectedRunId),
      api.getRunServers(selectedRunId).catch(() => []),
      api.getRunRequests(selectedRunId).catch(() => []),
    ])
      .then(([all, runServers, runRequests]) => {
        if (!cancelled) {
          setEvents(all);
          setServers(runServers);
          setSpecs(runRequests);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          notifications.show({
            title: "Failed to load trace",
            message: errorMessage(error),
            color: "red",
          });
        }
      })
      .finally(() => {
        if (!cancelled) setEventsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedRunId]);

  const selectedRun = runs.find((run) => run.id === selectedRunId) ?? null;
  const totalPages = Math.max(1, Math.ceil(events.length / PAGE_SIZE));
  const pageItems = events.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  return (
    <Stack gap="md">
      <Card withBorder>
        <Group justify="space-between">
          <Title order={4}>Run history</Title>
          <Button variant="default" onClick={() => void loadRuns()}>
            Refresh
          </Button>
        </Group>

        {loading ? (
          <Text c="dimmed" mt="md">
            Loading…
          </Text>
        ) : runs.length === 0 ? (
          <Text c="dimmed" mt="md">
            No runs yet. Run a simulation from the Dashboard to record history.
          </Text>
        ) : (
          <Table striped highlightOnHover withTableBorder mt="md">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Run</Table.Th>
                <Table.Th>Generated at</Table.Th>
                <Table.Th>Requests</Table.Th>
                <Table.Th>Started</Table.Th>
                <Table.Th>Finished</Table.Th>
                <Table.Th>Dropped</Table.Th>
                <Table.Th>Events</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {runs.map((run) => (
                <Table.Tr key={run.id}>
                  <Table.Td>{run.id}</Table.Td>
                  <Table.Td>{new Date(run.generated_at).toLocaleString()}</Table.Td>
                  <Table.Td>{run.summary.total_requests}</Table.Td>
                  <Table.Td>{run.summary.started}</Table.Td>
                  <Table.Td>{run.summary.finished}</Table.Td>
                  <Table.Td>{run.summary.dropped}</Table.Td>
                  <Table.Td>{run.event_count}</Table.Td>
                  <Table.Td>
                    <Group gap="xs" justify="flex-end" wrap="nowrap">
                      <Button
                        size="compact-xs"
                        variant="light"
                        leftSection={<IconEye size={14} />}
                        onClick={() => onSelectRun(run.id)}
                      >
                        View
                      </Button>
                      <Button
                        size="compact-xs"
                        variant="default"
                        component="a"
                        href={api.runDownloadUrl(run.id)}
                        leftSection={<IconDownload size={14} />}
                      >
                        Download
                      </Button>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        )}
      </Card>

      {selectedRun && (
        <>
          <Card withBorder>
            <Group justify="space-between">
              <Title order={4}>Timeline · {selectedRun.id}</Title>
              <Anchor href={api.runDownloadUrl(selectedRun.id)} size="sm">
                Download run.jsonl
              </Anchor>
            </Group>

            {eventsLoading ? (
              <Text c="dimmed" mt="md">
                Loading…
              </Text>
            ) : (
              <TimelineChart events={events} specs={specs} servers={servers} />
            )}
          </Card>

          <Card withBorder>
            <Title order={4}>Trace · {selectedRun.id}</Title>

            <Table striped highlightOnHover withTableBorder mt="md">
              <Table.Thead>
                <Table.Tr>
                  <Table.Th w={60}>t</Table.Th>
                  <Table.Th>Event</Table.Th>
                  <Table.Th>Request</Table.Th>
                  <Table.Th>Server</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {eventsLoading ? (
                  <Table.Tr>
                    <Table.Td colSpan={4}>
                      <Text c="dimmed">Loading…</Text>
                    </Table.Td>
                  </Table.Tr>
                ) : pageItems.length === 0 ? (
                  <Table.Tr>
                    <Table.Td colSpan={4}>
                      <Text c="dimmed">No events.</Text>
                    </Table.Td>
                  </Table.Tr>
                ) : (
                  pageItems.map((event, index) => (
                    <Table.Tr key={`${event.t}-${event.event}-${event.request_id}-${index}`}>
                      <Table.Td>{event.t}</Table.Td>
                      <Table.Td>{event.event}</Table.Td>
                      <Table.Td>{event.request_id}</Table.Td>
                      <Table.Td>{event.server_id ?? "—"}</Table.Td>
                    </Table.Tr>
                  ))
                )}
              </Table.Tbody>
            </Table>

            <Pagination value={page} onChange={setPage} total={totalPages} mt="md" />
          </Card>
        </>
      )}
    </Stack>
  );
}
