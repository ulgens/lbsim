import { useState } from "react";
import type { ReactNode } from "react";
import { ActionIcon, Collapse, Group, Stack, Text } from "@mantine/core";
import { IconChevronDown } from "@tabler/icons-react";

interface Props {
  title: string;
  defaultOpen?: boolean;
  children: ReactNode;
}

export function CollapsibleSection({ title, defaultOpen = true, children }: Props) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <Stack gap="xs">
      <Group justify="space-between">
        <Text fw={600} size="lg">
          {title}
        </Text>
        <ActionIcon
          variant="subtle"
          onClick={() => setOpen((value) => !value)}
          aria-label={`${open ? "Collapse" : "Expand"} ${title}`}
        >
          <IconChevronDown
            size={18}
            style={{ transform: open ? "rotate(180deg)" : "none", transition: "transform 150ms" }}
          />
        </ActionIcon>
      </Group>
      <Collapse expanded={open}>{children}</Collapse>
    </Stack>
  );
}
