import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ResumePage from "./ResumePage";

const json = (body: unknown) => new Response(JSON.stringify(body));
const data = {
  name: "Asha", email: "a@example.com", phone: "", links: [], summary: "", skills: ["Python"],
  education: [], experience: [], certifications: [],
  projects: [{ name: "Library", technologies: ["FastAPI"], bullets: ["Was testing"] }],
};
const version = {
  id: "v1", resume_id: "r1", number: 1, confirmed: true, data, unverified: ["Rust"],
  extraction: null, suggestions: null, score: 40,
  rules: [{ rule: "Email", points: 10, maximum: 10 }],
  findings: [{ id: "f1", rule: "Action verbs", message: "Start with a verb.",
    evidence: "Was testing", suggestion: "Tested", decision: "pending" }],
};
const resumes = [{ id: "r1", title: "cv.pdf", versions: [{ id: "v1", number: 1, confirmed: true, score: 40 }] }];

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows warnings and score, saves edits and accepts a suggestion", async () => {
  const fetchMock = vi.fn(async (url: string, _options: RequestInit) => {
    if (url.endsWith("files?limit=100")) return json([]);
    if (url.endsWith("/resumes")) return json(resumes);
    return json(version);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<ResumePage />);
  fireEvent.click(await screen.findByRole("button", { name: "Version 1 (40/100)" }));
  expect(await screen.findByText("Quality score: 40/100")).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toContain("Rust");

  fireEvent.change(screen.getByLabelText("Skills (separated by commas)"), { target: { value: "Python, SQL" } });
  fireEvent.click(screen.getByRole("button", { name: "Save reviewed details" }));
  await vi.waitFor(() => expect(fetchMock.mock.calls.some(([, o]) => o.method === "PUT")).toBe(true));
  const sent = JSON.parse(fetchMock.mock.calls.find(([, o]) => o.method === "PUT")![1].body as string);
  expect(sent.skills).toEqual(["Python", "SQL"]);
  expect(sent.projects[0].technologies).toEqual(["FastAPI"]);

  fireEvent.click(screen.getByRole("button", { name: "Accept" }));
  await vi.waitFor(() =>
    expect(fetchMock.mock.calls.some(([u]) => u.endsWith("findings/f1/decision"))).toBe(true));
});
