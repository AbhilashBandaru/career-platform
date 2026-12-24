import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import InterviewPage from "./InterviewPage";

const json = (body: unknown) => new Response(JSON.stringify(body));
const session = {
  id: "i1", job_title: "Developer", kind: "mixed", status: "active", waiting: false, error: null,
  current_question_id: "q1", report: null,
  questions: [{ id: "q1", category: "technical", text: "What is an index?", follow_up: false,
    answer: null, feedback: null }],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("resumes a session and sends an answer", async () => {
  const fetchMock = vi.fn(async (url: string, _options: RequestInit) => {
    if (url.endsWith("/jobs") || url.endsWith("/resumes")) return json([]);
    if (url.endsWith("/interviews"))
      return json([{ id: "i1", job_title: "Developer", kind: "mixed", status: "active", overall: null }]);
    return json(session);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<InterviewPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Resume" }));
  expect(await screen.findByText("technical: What is an index?")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "It speeds up lookups." } });
  fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
  await vi.waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/q1/answer"))).toBe(true));
});
