import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MantineProvider } from "@mantine/core";

import { ServerTable } from "./ServerTable";
import type { Server } from "../types";

const servers: Server[] = [
  { id: "s1", cpu_units_per_tick: 10, mem_mb: 1024, rate_limit_per_sec: 2 },
  { id: "s2", cpu_units_per_tick: 5, mem_mb: 512, rate_limit_per_sec: 1 },
];

function renderTable(props: { servers?: Server[]; loading?: boolean } = {}) {
  return render(
    <MantineProvider>
      <ServerTable
        servers={props.servers ?? []}
        loading={props.loading ?? false}
        onCreate={vi.fn()}
        onEdit={vi.fn()}
        onChanged={vi.fn()}
      />
    </MantineProvider>,
  );
}

describe("ServerTable", () => {
  it("renders a row per server", () => {
    renderTable({ servers });
    expect(screen.getByText("s1")).toBeInTheDocument();
    expect(screen.getByText("s2")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
    expect(screen.getByText("1024")).toBeInTheDocument();
  });

  it("shows an empty state when there are no servers", () => {
    renderTable({ servers: [] });
    expect(screen.getByText(/No servers configured/)).toBeInTheDocument();
  });

  it("shows a loading state", () => {
    renderTable({ loading: true });
    expect(screen.getByText(/Loading/)).toBeInTheDocument();
  });
});
