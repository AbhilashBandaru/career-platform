/// <reference types="node" />
// Automated accessibility rules on every page, plus colour contrast from the stylesheet.
import { cleanup, render, screen } from "@testing-library/react";
import axe from "axe-core";
import { readFileSync } from "node:fs";
import { afterEach, expect, it, vi } from "vitest";
import AccountPage from "./AccountPage";
import CareerPage from "./CareerPage";
import DashboardPage from "./DashboardPage";
import DocumentsPage from "./DocumentsPage";
import FilesPage from "./FilesPage";
import InterviewPage from "./InterviewPage";
import JobsPage from "./JobsPage";
import ResumePage from "./ResumePage";
import SignIn from "./SignIn";

const board = { files: 0, resume_score: null, jobs: {}, best_match: null, interviews: 0,
  latest_interview: null, goals: [], profile: { have: [], gaps: [] } };
const health = { status: "ok", database: { ok: true, message: "" }, ai_model: { ok: true, message: "" } };

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const pages = {
  SignIn: <SignIn onSignedIn={() => {}} />,
  Dashboard: <DashboardPage />,
  Files: <FilesPage />,
  Resume: <ResumePage />,
  Jobs: <JobsPage />,
  Documents: <DocumentsPage />,
  Interview: <InterviewPage />,
  Career: <CareerPage />,
  Account: <AccountPage account={{ email: "a@example.com", created_at: "" }} onDeleted={() => {}} />,
};

it.each(Object.entries(pages))("%s page passes automated accessibility rules", async (_name, page) => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    new Response(JSON.stringify(url.includes("dashboard") ? board : url.includes("health") ? health : []))));
  const { container } = render(page);
  await screen.findByRole("heading", { level: 1 });
  await new Promise((done) => setTimeout(done, 20));
  const result = await axe.run(container, {
    rules: { "color-contrast": { enabled: false }, region: { enabled: false } },
  });
  expect(result.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
});

const luminance = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a: string, b: string) => {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
};

it("text colours meet 4.5:1 contrast in light and dark themes", () => {
  const css = readFileSync("src/styles.css", "utf8");
  const values = (name: string) => [...css.matchAll(new RegExp(`--${name}: (#[0-9a-f]{6})`, "g"))].map((m) => m[1]);
  const [pages_, inks, goods, bads] = ["page", "ink", "good", "bad"].map(values);
  expect(pages_).toHaveLength(2);
  pages_.forEach((background, theme) => {
    for (const colour of [inks[theme], goods[theme], bads[theme]])
      expect(ratio(colour, background)).toBeGreaterThanOrEqual(4.5);
  });
});
