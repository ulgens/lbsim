import { useEffect } from "react";
import { Button, Group, Modal, NumberInput, Stack, TextInput } from "@mantine/core";
import { useForm } from "@mantine/form";
import { notifications } from "@mantine/notifications";

import { api, errorMessage } from "../api";
import type { Server } from "../types";

interface Props {
  opened: boolean;
  server: Server | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

interface FormValues {
  id: string;
  cpu_units_per_tick: number;
  mem_mb: number;
  rate_limit_per_sec: number;
}

export function ServerForm({ opened, server, onClose, onSaved }: Props) {
  const form = useForm<FormValues>({
    initialValues: { id: "", cpu_units_per_tick: 1, mem_mb: 1, rate_limit_per_sec: 1 },
    validate: {
      id: (value) => (value.trim().length > 0 ? null : "ID is required"),
      cpu_units_per_tick: (value) =>
        Number(value) > 0 ? null : "Must be a positive integer",
      mem_mb: (value) => (Number(value) > 0 ? null : "Must be a positive integer"),
      rate_limit_per_sec: (value) =>
        Number(value) >= 1 ? null : "Must be at least 1",
    },
  });

  useEffect(() => {
    if (!opened) return;
    if (server) {
      form.setValues({
        id: server.id,
        cpu_units_per_tick: server.cpu_units_per_tick,
        mem_mb: server.mem_mb,
        rate_limit_per_sec: server.rate_limit_per_sec,
      });
    } else {
      form.reset();
    }
  }, [opened, server]);

  const handleSubmit = form.onSubmit(async (values) => {
    const payload: Server = {
      id: values.id.trim(),
      cpu_units_per_tick: Number(values.cpu_units_per_tick),
      mem_mb: Number(values.mem_mb),
      rate_limit_per_sec: Number(values.rate_limit_per_sec),
    };
    try {
      if (server) {
        await api.updateServer(server.id, payload);
        notifications.show({ message: "Server updated", color: "green" });
      } else {
        await api.createServer(payload);
        notifications.show({ message: "Server created", color: "green" });
      }
      await onSaved();
      onClose();
    } catch (error) {
      notifications.show({ title: "Save failed", message: errorMessage(error), color: "red" });
    }
  });

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title={server ? `Edit server "${server.id}"` : "Add server"}
      centered
    >
      <form onSubmit={handleSubmit}>
        <Stack>
          <TextInput
            label="ID"
            placeholder="e.g. s1"
            disabled={server !== null}
            withAsterisk
            {...form.getInputProps("id")}
          />
          <NumberInput
            label="CPU units per tick"
            allowDecimal={false}
            min={1}
            withAsterisk
            value={form.values.cpu_units_per_tick}
            error={form.errors.cpu_units_per_tick}
            onChange={(value) => form.setFieldValue("cpu_units_per_tick", Number(value) || 0)}
          />
          <NumberInput
            label="Memory (MB)"
            allowDecimal={false}
            min={1}
            withAsterisk
            value={form.values.mem_mb}
            error={form.errors.mem_mb}
            onChange={(value) => form.setFieldValue("mem_mb", Number(value) || 0)}
          />
          <NumberInput
            label="Rate limit (starts per second)"
            allowDecimal={false}
            min={1}
            withAsterisk
            value={form.values.rate_limit_per_sec}
            error={form.errors.rate_limit_per_sec}
            onChange={(value) => form.setFieldValue("rate_limit_per_sec", Number(value) || 0)}
          />
          <Group justify="flex-end" mt="md">
            <Button variant="default" onClick={onClose} type="button">
              Cancel
            </Button>
            <Button type="submit">Save</Button>
          </Group>
        </Stack>
      </form>
    </Modal>
  );
}
