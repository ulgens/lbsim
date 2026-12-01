import { describe, expect, it } from "vitest";

import { ApiError, errorMessage } from "./api";

describe("ApiError", () => {
  it("carries the status code and message", () => {
    const error = new ApiError(404, "not found");
    expect(error.status).toBe(404);
    expect(error.message).toBe("not found");
    expect(error.name).toBe("ApiError");
  });
});

describe("errorMessage", () => {
  it("returns the ApiError message", () => {
    expect(errorMessage(new ApiError(500, "server error"))).toBe("server error");
  });

  it("returns the message of a generic Error", () => {
    expect(errorMessage(new Error("boom"))).toBe("boom");
  });

  it("falls back to a generic message for unknown values", () => {
    expect(errorMessage("???" as unknown)).toBe("Unknown error");
    expect(errorMessage(undefined)).toBe("Unknown error");
  });
});
