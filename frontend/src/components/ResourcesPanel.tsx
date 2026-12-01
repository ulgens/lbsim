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
            <Table.Th>Rate limit</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {usage.map((server) => {
            const memPercent =
              server.mem_total_mb > 0
                ? Math.min(100, Math.round((server.mem_used_mb / server.mem_total_mb) * 100))
                : 0;

            return (
              <Table.Tr key={server.server_id}>
                <Table.Td>{server.server_id}</Table.Td>
                <Table.Td>
                  {server.busy ? (
                    <Badge color="green" variant="light">
                      Busy · {server.running_request_id}
                    </Badge>
                  ) : (
                    <Badge color="gray" variant="light">
                      Idle
                    </Badge>
                  )}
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
                  {server.starts_this_tick} / {server.rate_limit_per_sec} starts
                </Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}
