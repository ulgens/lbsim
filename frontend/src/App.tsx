import { useCallback, useEffect, useState } from "react";
import {
  ActionIcon,
  AppShell,
  Container,
  Group,
  Stack,
  Tabs,
  Title,
  useComputedColorScheme,
  useMantineColorScheme,
} from "@mantine/core";
import { IconMoon, IconSun } from "@tabler/icons-react";

import { api } from "./api";
import { HistoryView } from "./components/HistoryView";
import { RequestsView } from "./components/RequestsView";
import { RunPanel } from "./components/RunPanel";
import { ServerForm } from "./components/ServerForm";
import { ServerTable } from "./components/ServerTable";
import { TimelineView } from "./components/TimelineView";
import { TraceView } from "./components/TraceView";
import { usePath } from "./router";
import type { RunMeta, Server } from "./types";

export default function App() {
  const { toggleColorScheme } = useMantineColorScheme();
  const computedScheme = useComputedColorScheme("light");

  const [servers, setServers] = useState<Server[]>([]);
  const [serversLoading, setServersLoading] = useState(true);
  const [latestRun, setLatestRun] = useState<RunMeta | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Server | null>(null);

  const { path, navigate } = usePath();
  const segments = path.split("/").filter(Boolean);
  const isHistory = segments[0] === "history";
  const activeTab = isHistory ? "history" : "dashboard";
  const selectedRunId = isHistory && segments[1] ? segments[1] : null;

  const navigateTab = (tab: string) => navigate(tab === "history" ? "/history" : "/");
  const openRun = (id: string) => navigate(`/history/${id}`);

  const loadServers = useCallback(async () => {
    setServersLoading(true);
    try {
      setServers(await api.listServers());
    } finally {
      setServersLoading(false);
    }
  }, []);

  const loadLatestRun = useCallback(async () => {
    try {
      setLatestRun(await api.getLatestRun());
    } catch {
      setLatestRun(null);
    }
  }, []);

  useEffect(() => {
    void loadServers();
    void loadLatestRun();
  }, [loadServers, loadLatestRun]);

  const openCreate = () => {
    setEditing(null);
    setFormOpen(true);
  };

  const openEdit = (server: Server) => {
    setEditing(server);
    setFormOpen(true);
  };

  return (
    <AppShell header={{ height: 60 }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Title order={3}>LBSim Dashboard</Title>
          <ActionIcon
            variant="default"
            size="lg"
            radius="md"
            onClick={toggleColorScheme}
            aria-label="Toggle color scheme"
          >
            {computedScheme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
          </ActionIcon>
        </Group>
      </AppShell.Header>

      <AppShell.Main>
        <Container size="lg">
          <Tabs value={activeTab}>
            <Tabs.List>
              <Tabs.Tab value="dashboard" onClick={() => navigateTab("dashboard")}>
                Dashboard
              </Tabs.Tab>
              <Tabs.Tab value="history" onClick={() => navigateTab("history")}>
                History
              </Tabs.Tab>
            </Tabs.List>

            <Tabs.Panel value="dashboard" pt="md">
              <Stack gap="md">
                <RunPanel latestRun={latestRun} onRun={loadLatestRun} />
                <ServerTable
                  servers={servers}
                  loading={serversLoading}
                  onCreate={openCreate}
                  onEdit={openEdit}
                  onChanged={loadServers}
                />
                <TimelineView latestRun={latestRun} servers={servers} />
                <TraceView latestRun={latestRun} />
                <RequestsView />
              </Stack>
            </Tabs.Panel>

            <Tabs.Panel value="history" pt="md">
              <HistoryView selectedRunId={selectedRunId} onSelectRun={openRun} />
            </Tabs.Panel>
          </Tabs>
        </Container>
      </AppShell.Main>

      <ServerForm
        opened={formOpen}
        server={editing}
        onClose={() => setFormOpen(false)}
        onSaved={loadServers}
      />
    </AppShell>
  );
}
