import { Badge, Progress, Stack, Table, Text } from "@mantine/core";

import type { ResourceUsage } from "../timeline";

interface Props {
  tick: number;
  usage: ResourceUsage[];
}

export function ResourcesPanel({ tick, usage }: Props) {
  return (
    <Stack gap="xs">
      <Text fw={600} size="sm">
        Resources at t={tick}
      </Text>

      <Table striped highlightOnHover withTableBorder>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Server</Table.Th>
            <Table.Th>CPU</Table.Th>
            <Table.Th w={220}>Memory</Table.Th>
            <Table.Th>Requests</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {usage.map((server) => {
            const running = server.running_request_ids.length;
            // The engine allocates the full cpu_units_per_tick whenever at least
            // one request runs (even split), so the busy total is all-or-nothing.
            const cpuUsed = running > 0 ? server.cpu_units_per_tick : 0;
            // Concurrency limit: min(cpu_units_per_tick, rate_limit_per_sec).
            const concurrencyLimit = Math.min(server.cpu_units_per_tick, server.rate_limit_per_sec);
            const memPercent =
              server.mem_total_mb > 0
                ? Math.min(100, Math.round((server.mem_used_mb / server.mem_total_mb) * 100))
                : 0;

            return (
              <Table.Tr key={server.server_id}>
                <Table.Td>
                  <Text size="sm" fw={600}>
                    {server.server_id}
                  </Text>
                </Table.Td>
                <Table.Td>
                  <Stack gap={2}>
                    {running === 0 ? (
                      <Badge color="gray" variant="light">
                        Idle
                      </Badge>
                    ) : (
                      <Badge color="green" variant="light">
                        {running} running
                      </Badge>
                    )}
                    <Text size="xs">
                      {cpuUsed} / {server.cpu_units_per_tick} cpu units
                    </Text>
                    {running > 0 && (
                      <Text size="xs" c="dimmed">
                        {server.running_request_ids.join(", ")}
                      </Text>
                    )}
                  </Stack>
                </Table.Td>
                <Table.Td>
                  <Stack gap={2}>
                    <Text size="xs">
                      {server.mem_used_mb} / {server.mem_total_mb} MB
                    </Text>
                    <Progress value={memPercent} size="sm" radius="xl" />
                  </Stack>
                </Table.Td>
                <Table.Td>
                  <Text size="xs">
                    {running} / {concurrencyLimit} requests
                  </Text>
                </Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}
