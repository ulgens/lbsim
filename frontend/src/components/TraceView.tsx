import { useCallback, useEffect, useState } from "react";
import { Group, Pagination, Select, Table, Text, TextInput } from "@mantine/core";
import { notifications } from "@mantine/notifications";

import { api, errorMessage } from "../api";
import { CollapsibleSection } from "./CollapsibleSection";
import type { RunEvent, RunMeta } from "../types";

interface Props {
  latestRun: RunMeta | null;
}

const PAGE_SIZE = 25;

const EVENT_TYPES = [
  { value: "", label: "All events" },
  { value: "REQUEST_ARRIVED", label: "Arrived" },
  { value: "REQUEST_STARTED", label: "Started" },
  { value: "REQUEST_FINISHED", label: "Finished" },
  { value: "REQUEST_DROPPED", label: "Dropped" },
];

export function TraceView({ latestRun }: Props) {
  const [items, setItems] = useState<RunEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [eventType, setEventType] = useState("");
  const [requestId, setRequestId] = useState("");
  const [serverId, setServerId] = useState("");

  const load = useCallback(async () => {
    if (!latestRun) {
      setItems([]);
      setTotal(0);
      return;
    }
    setLoading(true);
    try {
      const data = await api.getEvents(PAGE_SIZE, (page - 1) * PAGE_SIZE);
      setItems(data.items);
      setTotal(data.total);
    } catch (error) {
      notifications.show({ title: "Failed to load trace", message: errorMessage(error), color: "red" });
    } finally {
      setLoading(false);
    }
  }, [latestRun, page]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setPage(1);
  }, [latestRun]);

  const filtered = items.filter((event) => {
    if (eventType && event.event !== eventType) return false;
    if (requestId && !event.request_id.includes(requestId)) return false;
    if (serverId && event.server_id !== serverId) return false;
    return true;
  });

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <CollapsibleSection title="Trace">
      {!latestRun ? (
        <Text c="dimmed">Run a simulation to see the event trace.</Text>
      ) : (
        <>
          <Group>
            <Select
              data={EVENT_TYPES}
              value={eventType}
              onChange={(value) => setEventType(value ?? "")}
              placeholder="Event type"
              clearable
              w={180}
            />
            <TextInput
              value={requestId}
              onChange={(event) => setRequestId(event.currentTarget.value)}
              placeholder="Filter by request id"
              w={180}
            />
            <TextInput
              value={serverId}
              onChange={(event) => setServerId(event.currentTarget.value)}
              placeholder="Filter by server id"
              w={180}
            />
          </Group>

          <Table striped highlightOnHover withTableBorder>
            <Table.Thead>
              <Table.Tr>
                <Table.Th w={60}>t</Table.Th>
                <Table.Th>Event</Table.Th>
                <Table.Th>Request</Table.Th>
                <Table.Th>Server</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {loading ? (
                <Table.Tr>
                  <Table.Td colSpan={4}>
                    <Text c="dimmed">Loading…</Text>
                  </Table.Td>
                </Table.Tr>
              ) : filtered.length === 0 ? (
                <Table.Tr>
                  <Table.Td colSpan={4}>
                    <Text c="dimmed">No matching events.</Text>
                  </Table.Td>
                </Table.Tr>
              ) : (
                filtered.map((event, index) => (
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

          <Pagination value={page} onChange={setPage} total={totalPages} />
        </>
      )}
    </CollapsibleSection>
  );
}
