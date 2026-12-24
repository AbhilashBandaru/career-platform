import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import DocumentsPage from "./DocumentsPage";

const json = (body: unknown) => new Response(JSON.stringify(body));
const collection = {
  id: "c1", name: "Policies",
  documents: [{ id: "d1", file_id: "f1", name: "leave.pdf", status: "succeeded", error: null }],
  messages: [{ id: "m1", question: "How much leave?", answer: "24 days.", status: "succeeded", error: null,
    citations: [{ file: "leave.pdf", page: 2, excerpt: "24 days of leave" }] }],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows an answer with its source and sends a new question", async () => {
  const fetchMock = vi.fn(async (url: string, _options: RequestInit) => {
    if (url.endsWith("files?limit=100")) return json([]);
    if (url.endsWith("/collections")) return json([{ id: "c1", name: "Policies" }]);
    return json(collection);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<DocumentsPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Policies" }));
  expect(await screen.findByText("24 days.")).toBeTruthy();
  expect(screen.getByText("Source: leave.pdf, page 2")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Ask about these documents"), { target: { value: "Notice period?" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  await vi.waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/questions"))).toBe(true));
});
