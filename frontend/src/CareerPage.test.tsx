import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import CareerPage from "./CareerPage";

const json = (body: unknown) => new Response(JSON.stringify(body));
const goal = {
  id: "g1", target_role: "Developer", hours_per_week: 8, deadline: "2027-05-01", extra_skills: [],
  progress: 0, hours_left: 16, over_deadline: 1, planning: null,
  items: [{ id: "i1", skill: "docker", hours: 16, week: null, reason: "You chose this skill",
    url: "https://docs.docker.com/get-started/", tasks: ["Build an image"], tailored: true, done: false }],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the roadmap, warns about the deadline and marks an item done", async () => {
  const fetchMock = vi.fn(async (url: string, _options: RequestInit) =>
    url.endsWith("/goals") ? json([goal]) : json(goal));
  vi.stubGlobal("fetch", fetchMock);
  render(<CareerPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Developer (0%)" }));
  expect(screen.getByRole("alert").textContent).toContain("do not fit");
  expect(screen.getByRole("link", { name: "Learning page for docker" })).toBeTruthy();
  fireEvent.click(screen.getByRole("checkbox"));
  await vi.waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith("/items/i1"))).toBe(true));
});
