import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import StatusPanel from "./StatusPanel";

const report = (status: string, ok: boolean) => ({
  status,
  database: { ok, message: "db message" },
  ai_model: { ok, message: "ai message" },
});
const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows a ready system", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply(report("ok", true))));
  render(<StatusPanel />);
  expect(await screen.findByText("Everything is ready.")).toBeTruthy();
  expect(screen.getByText("Database: ready")).toBeTruthy();
});

it("shows the report even with status 503", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply(report("down", false), 503)));
  render(<StatusPanel />);
  expect(await screen.findByText("Database: not ready")).toBeTruthy();
});

it("explains a stopped backend and can retry", async () => {
  const fetchMock = vi.fn()
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValue(reply(report("ok", true)));
  vi.stubGlobal("fetch", fetchMock);
  render(<StatusPanel />);
  expect(await screen.findByText(/backend is not responding/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Check again" }));
  expect(await screen.findByText("Everything is ready.")).toBeTruthy();
});
