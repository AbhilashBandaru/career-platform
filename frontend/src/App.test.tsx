import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const signedIn = { user: { email: "asha@example.com", created_at: "2026-01-01" }, csrf_token: "tok" };
const healthy = { status: "ok", database: { ok: true, message: "" }, ai_model: { ok: true, message: "" } };

const board = { files: 0, resume_score: null, jobs: {}, best_match: null, interviews: 0,
  latest_interview: null, goals: [], profile: { have: [], gaps: [] } };

function server(routes: Record<string, () => Response>) {
  const mock = vi.fn(async (url: string, options: RequestInit = {}) => {
    const key = `${options.method ?? "GET"} ${url.replace("/api/v1/", "")}`;
    return routes[key]?.() ?? json({ error: { message: `No route ${key}` } }, 404);
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

it("signs in, then signs out sending the CSRF token", async () => {
  const fetchMock = server({
    "GET auth/me": () => json({ error: { message: "Please sign in." } }, 401),
    "POST auth/login": () => json(signedIn),
    "GET health": () => json(healthy),
    "GET career/dashboard": () => json(board),
    "POST auth/logout": () => new Response(null, { status: 204 }),
  });
  render(<App />);
  await screen.findByText("Sign in to continue.");
  type("Email", "asha@example.com");
  type("Password", "correct-horse-battery");
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("Everything is ready.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(await screen.findByText("Sign in to continue.")).toBeTruthy();
  const logoutCall = fetchMock.mock.calls.find(([url]) => url.endsWith("logout"))!;
  expect((logoutCall[1]!.headers as Record<string, string>)["X-CSRF-Token"]).toBe("tok");
});

it("shows the server's message when sign in fails", async () => {
  server({
    "GET auth/me": () => json({}, 401),
    "POST auth/login": () => json({ error: { message: "Email or password is not correct." } }, 401),
  });
  render(<App />);
  await screen.findByText("Sign in to continue.");
  type("Email", "asha@example.com");
  type("Password", "wrong-password");
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Email or password is not correct.");
});

it("creates an account", async () => {
  server({
    "GET auth/me": () => json({}, 401),
    "POST auth/register": () => json(signedIn, 201),
    "GET health": () => json(healthy),
    "GET career/dashboard": () => json(board),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Create a new account" }));
  type("Email", "asha@example.com");
  type("Password (at least 10 characters)", "correct-horse-battery");
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("button", { name: "Sign out" })).toBeTruthy();
});

it("deletes the account and returns to sign in", async () => {
  server({
    "GET auth/me": () => json(signedIn),
    "GET health": () => json(healthy),
    "GET career/dashboard": () => json(board),
    "DELETE auth/me": () => new Response(null, { status: 204 }),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Account" }));
  type("Enter your password to delete", "correct-horse-battery");
  fireEvent.click(screen.getByRole("button", { name: "Delete my account" }));
  expect(await screen.findByText("Sign in to continue.")).toBeTruthy();
});
