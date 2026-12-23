import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import FilesPage from "./FilesPage";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const item = (status: string, error: string | null = null) =>
  ({ id: "1", name: "cv.pdf", size: 10, status, error });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows an empty list and an upload error", async () => {
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options: RequestInit) =>
    options.method === "POST"
      ? json({ error: { message: "The file is empty." } }, 400)
      : json([])));
  render(<FilesPage />);
  await screen.findByText(/No files yet/);
  fireEvent.change(screen.getByLabelText(/Upload a PDF/), {
    target: { files: [new File([""], "cv.pdf")] },
  });
  expect((await screen.findByRole("alert")).textContent).toBe("The file is empty.");
});

it("shows the text of a ready file", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    url.endsWith("/text") ? json({ pages: ["Python developer"] }) : json([item("succeeded")])));
  render(<FilesPage />);
  fireEvent.click(await screen.findByRole("button", { name: "View text" }));
  expect(await screen.findByText("Python developer")).toBeTruthy();
});

it("offers retry for a failed file", async () => {
  const fetchMock = vi.fn(async (url: string) =>
    url.endsWith("/retry") ? json(item("queued")) : json([item("failed", "Damaged.")]));
  vi.stubGlobal("fetch", fetchMock);
  render(<FilesPage />);
  expect(await screen.findByText("Failed: Damaged.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  await vi.waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/retry"))).toBe(true));
});
