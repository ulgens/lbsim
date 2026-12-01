import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MantineProvider } from "@mantine/core";

import { ServerForm } from "./ServerForm";

function renderForm() {
  return render(
    <MantineProvider>
      <ServerForm opened server={null} onClose={vi.fn()} onSaved={vi.fn()} />
    </MantineProvider>,
  );
}

describe("ServerForm", () => {
  it("renders the form fields", () => {
    renderForm();
    // `withAsterisk` appends "*" to the label text, so match with a regex.
    expect(screen.getAllByLabelText(/ID/).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText(/CPU units per tick/).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText(/Memory/).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText(/Rate limit/).length).toBeGreaterThan(0);
  });

  it("shows a validation error when the id is empty", async () => {
    renderForm();
    await userEvent.click(screen.getAllByRole("button", { name: "Save" })[0]);
    expect(await screen.findByText("ID is required")).toBeInTheDocument();
  });
});
