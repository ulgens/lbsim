import { useEffect, useState } from "react";
import { Table, Text } from "@mantine/core";
import { notifications } from "@mantine/notifications";

import { api, errorMessage } from "../api";
import { CollapsibleSection } from "./CollapsibleSection";
import type { RequestSpec } from "../types";

export function RequestsView() {
  const [requests, setRequests] = useState<RequestSpec[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        setRequests(await api.listRequests());
      } catch (error) {
        notifications.show({
          title: "Failed to load requests",
          message: errorMessage(error),
          color: "red",
        });
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  return (
    <CollapsibleSection title="Requests">
      <Table striped highlightOnHover withTableBorder>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>t</Table.Th>
            <Table.Th>Request</Table.Th>
            <Table.Th>Work units</Table.Th>
            <Table.Th>Memory (MB)</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {loading ? (
            <Table.Tr>
              <Table.Td colSpan={4}>
                <Text c="dimmed">Loading…</Text>
              </Table.Td>
            </Table.Tr>
          ) : requests.length === 0 ? (
            <Table.Tr>
              <Table.Td colSpan={4}>
                <Text c="dimmed">No requests configured.</Text>
              </Table.Td>
            </Table.Tr>
          ) : (
            requests.map((request) => (
              <Table.Tr key={request.request_id}>
                <Table.Td>{request.t}</Table.Td>
                <Table.Td>{request.request_id}</Table.Td>
                <Table.Td>{request.work_units}</Table.Td>
                <Table.Td>{request.mem_mb}</Table.Td>
              </Table.Tr>
            ))
          )}
        </Table.Tbody>
      </Table>
    </CollapsibleSection>
  );
}
