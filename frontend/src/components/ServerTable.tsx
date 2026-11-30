import { useState } from "react";
import { ActionIcon, Button, Group, Modal, Table, Text } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { IconPencil, IconPlus, IconTrash } from "@tabler/icons-react";

import { api, errorMessage } from "../api";
import type { Server } from "../types";

interface Props {
  servers: Server[];
  loading: boolean;
  onCreate: () => void;
  onEdit: (server: Server) => void;
  onChanged: () => Promise<void>;
}

export function ServerTable({ servers, loading, onCreate, onEdit, onChanged }: Props) {
  const [deleting, setDeleting] = useState<Server | null>(null);

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      await api.deleteServer(deleting.id);
      notifications.show({ message: `Server "${deleting.id}" deleted`, color: "green" });
      await onChanged();
    } catch (error) {
      notifications.show({ title: "Delete failed", message: errorMessage(error), color: "red" });
    } finally {
      setDeleting(null);
    }
  };

  return (
    <>
      <Group justify="space-between" mb="sm">
        <Text fw={600} size="lg">
          Servers
        </Text>
        <Button leftSection={<IconPlus size={16} />} onClick={onCreate}>
          Add server
        </Button>
      </Group>

      <Table striped highlightOnHover withTableBorder>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>ID</Table.Th>
            <Table.Th>CPU / tick</Table.Th>
            <Table.Th>Memory (MB)</Table.Th>
            <Table.Th>Rate limit / sec</Table.Th>
            <Table.Th w={100}>Actions</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {loading ? (
            <Table.Tr>
              <Table.Td colSpan={5}>
                <Text c="dimmed">Loading…</Text>
              </Table.Td>
            </Table.Tr>
          ) : servers.length === 0 ? (
            <Table.Tr>
              <Table.Td colSpan={5}>
                <Text c="dimmed">No servers configured. Add one to get started.</Text>
              </Table.Td>
            </Table.Tr>
          ) : (
            servers.map((server) => (
              <Table.Tr key={server.id}>
                <Table.Td>{server.id}</Table.Td>
                <Table.Td>{server.cpu_units_per_tick}</Table.Td>
                <Table.Td>{server.mem_mb}</Table.Td>
                <Table.Td>{server.rate_limit_per_sec}</Table.Td>
                <Table.Td>
                  <Group gap="xs">
                    <ActionIcon
                      variant="subtle"
                      onClick={() => onEdit(server)}
                      aria-label={`Edit ${server.id}`}
                    >
                      <IconPencil size={16} />
                    </ActionIcon>
                    <ActionIcon
                      variant="subtle"
                      color="red"
                      onClick={() => setDeleting(server)}
                      aria-label={`Delete ${server.id}`}
                    >
                      <IconTrash size={16} />
                    </ActionIcon>
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))
          )}
        </Table.Tbody>
      </Table>

      <Modal
        opened={deleting !== null}
        onClose={() => setDeleting(null)}
        title="Delete server"
        centered
      >
        <Text>
          Delete server &quot;{deleting?.id}&quot;? This cannot be undone.
        </Text>
        <Group justify="flex-end" mt="md">
          <Button variant="default" onClick={() => setDeleting(null)}>
            Cancel
          </Button>
          <Button color="red" onClick={confirmDelete}>
            Delete
          </Button>
        </Group>
      </Modal>
    </>
  );
}
