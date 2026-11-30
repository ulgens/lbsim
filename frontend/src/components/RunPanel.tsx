import { useState } from "react";
import { Button, Card, Group, SimpleGrid, Text, Title } from "@mantine/core";
import { notifications } from "@mantine/notifications";

import { api, errorMessage } from "../api";
import type { RunMeta } from "../types";

interface Props {
  latestRun: RunMeta | null;
  onRun: () => Promise<void>;
}

export function RunPanel({ latestRun, onRun }: Props) {
  const [running, setRunning] = useState(false);

  const handleRun = async () => {
    setRunning(true);
    try {
      await api.createRun();
      notifications.show({ message: "Simulation complete", color: "green" });
      await onRun();
    } catch (error) {
      notifications.show({ title: "Run failed", message: errorMessage(error), color: "red" });
    } finally {
      setRunning(false);
    }
  };

  return (
    <Card withBorder>
      <Group justify="space-between">
        <Title order={4}>Simulation</Title>
        <Button onClick={handleRun} loading={running}>
          Run simulation
        </Button>
      </Group>

      {latestRun ? (
        <SimpleGrid cols={{ base: 2, sm: 4 }} mt="md">
          <SummaryStat label="Total requests" value={latestRun.summary.total_requests} />
          <SummaryStat label="Started" value={latestRun.summary.started} />
          <SummaryStat label="Finished" value={latestRun.summary.finished} />
          <SummaryStat label="Dropped" value={latestRun.summary.dropped} />
        </SimpleGrid>
      ) : (
        <Text c="dimmed" mt="md">
          No run yet. Click &quot;Run simulation&quot; to generate a trace.
        </Text>
      )}
    </Card>
  );
}

function SummaryStat({ label, value }: { label: string; value: number }) {
  return (
    <Card withBorder padding="sm">
      <Text size="xs" c="dimmed" tt="uppercase">
        {label}
      </Text>
      <Text size="xl" fw={700}>
        {value}
      </Text>
    </Card>
  );
}
