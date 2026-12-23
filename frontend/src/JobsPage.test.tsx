import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import JobsPage from "./JobsPage";

const json = (body: unknown) => new Response(JSON.stringify(body));
const job = {
  id: "j1", status: "saved", confirmed: true, unverified: [], extraction: null,
  data: { title: "Developer", company: "Example", required_skills: ["Python"], preferred_skills: [],
    min_years: 0, responsibilities: [] },
  matches: [{ version_id: "v1", resume: "cv.pdf", version: 1, score: 50,
    parts: [{ part: "Required skills", points: 50, maximum: 100 }],
    skills: [{ skill: "Kafka", kind: "required", status: "missing", evidence: "" }] }],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the score breakdown, missing skills and saves edits", async () => {
  const fetchMock = vi.fn(async (url: string, _options: RequestInit) => {
    if (url.endsWith("/resumes"))
      return json([{ id: "r", title: "cv.pdf", file_id: "f", versions: [{ id: "v1", number: 1, confirmed: true }] }]);
    if (url.endsWith("/jobs"))
      return json([{ id: "j1", title: "Developer", company: "Example", status: "saved", score: 50, missing: ["Kafka"] }]);
    return json(job);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<JobsPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Open" }));
  expect(await screen.findByText("50/100 with cv.pdf, version 1")).toBeTruthy();
  expect(screen.getByText("Kafka: missing (required)")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Required skills (separated by commas)"),
    { target: { value: "Python, SQL" } });
  fireEvent.click(screen.getByRole("button", { name: "Save reviewed job" }));
  await vi.waitFor(() => expect(fetchMock.mock.calls.some(([, o]) => o.method === "PUT")).toBe(true));
  const sent = JSON.parse(fetchMock.mock.calls.find(([, o]) => o.method === "PUT")![1].body as string);
  expect(sent.required_skills).toEqual(["Python", "SQL"]);
});
