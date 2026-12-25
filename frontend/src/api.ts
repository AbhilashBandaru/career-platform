export type Check = { ok: boolean; message: string };
export type Health = { status: "ok" | "degraded" | "down"; database: Check; ai_model: Check };
export type Account = { email: string; created_at: string };
type SignedIn = { user: Account; csrf_token: string };

// Held in memory only. The session cookie itself cannot be read by scripts.
let csrfToken = "";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call(path: string, method = "GET", body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {};
  const isForm = body instanceof FormData; // the browser sets this header itself for files
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken;
  let response: Response;
  try {
    response = await fetch(`/api/v1/${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check that the app is running.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(response.status, data?.error?.message ?? "The server could not do that.");
  }
  return response;
}

async function signedIn(response: Response): Promise<Account> {
  const data: SignedIn = await response.json();
  csrfToken = data.csrf_token;
  return data.user;
}

export const currentAccount = async () => signedIn(await call("auth/me"));
export const register = async (email: string, password: string) =>
  signedIn(await call("auth/register", "POST", { email, password }));
export const login = async (email: string, password: string) =>
  signedIn(await call("auth/login", "POST", { email, password }));
export const logout = async () => void (await call("auth/logout", "POST"));
export const changePassword = async (current_password: string, new_password: string) =>
  void (await call("auth/password", "POST", { current_password, new_password }));
export const exportData = async (): Promise<unknown> => (await call("auth/export")).json();
export const deleteAccount = async (password: string) =>
  void (await call("auth/me", "DELETE", { password }));

export async function fetchHealth(): Promise<Health> {
  const response = await fetch("/api/v1/health");
  // 503 still carries a useful report, so it is not treated as a failure.
  if (!response.ok && response.status !== 503) throw new Error("Unexpected response");
  return response.json();
}

export type FileItem = {
  id: string; name: string; size: number; error: string | null;
  status: "queued" | "running" | "succeeded" | "failed";
};
export const listFiles = async (): Promise<FileItem[]> => (await call("files?limit=100")).json();
export const uploadFile = async (file: File) => {
  const form = new FormData();
  form.append("file", file);
  await call("files", "POST", form);
};
export const fileText = async (id: string): Promise<string[]> =>
  (await (await call(`files/${id}/text`)).json()).pages;
export const retryFile = async (id: string) => void (await call(`files/${id}/retry`, "POST"));
export const deleteFile = async (id: string) => void (await call(`files/${id}`, "DELETE"));

export type Education = { institution: string; degree: string; years: string };
export type Experience = { title: string; organisation: string; dates: string; bullets: string[] };
export type Project = { name: string; technologies: string[]; bullets: string[] };
export type ResumeData = {
  name: string; email: string; phone: string; links: string[]; summary: string; skills: string[];
  education: Education[]; experience: Experience[]; projects: Project[]; certifications: string[];
};
type TaskState = { status: "queued" | "running" | "succeeded" | "failed"; error: string | null } | null;
export type Finding = {
  id: string; rule: string; message: string; evidence: string;
  suggestion: string | null; decision: "pending" | "accepted" | "rejected";
};
export type Version = {
  id: string; resume_id: string; number: number; confirmed: boolean; data: ResumeData | null;
  unverified: string[]; extraction: TaskState; suggestions: TaskState; score: number | null;
  rules: { rule: string; points: number; maximum: number }[]; findings: Finding[];
};
export type ResumeItem = {
  id: string; title: string; file_id: string;
  versions: { id: string; number: number; confirmed: boolean; score: number | null }[];
};

const version = async (path: string, method = "GET", body?: unknown): Promise<Version> =>
  (await call(`resumes/${path}`, method, body)).json();
export const listResumes = async (): Promise<ResumeItem[]> => (await call("resumes")).json();
export const createResume = async (file_id: string): Promise<Version> =>
  (await call("resumes", "POST", { file_id })).json();
export const getVersion = (id: string) => version(`versions/${id}`);
export const saveVersion = (id: string, data: ResumeData) => version(`versions/${id}`, "PUT", data);
export const versionAction = (id: string, action: "retry" | "analyse" | "suggest" | "apply") =>
  version(`versions/${id}/${action}`, "POST");
export const decide = (id: string, decision: Finding["decision"]) =>
  version(`findings/${id}/decision`, "POST", { decision });
export const deleteResume = async (id: string) => void (await call(`resumes/${id}`, "DELETE"));

export type JobData = {
  title: string; company: string; required_skills: string[]; preferred_skills: string[];
  min_years: number; responsibilities: string[];
};
export type JobStatus = "saved" | "applied" | "interviewing" | "offer" | "rejected";
export type Match = {
  version_id: string; resume: string; version: number; score: number;
  parts: { part: string; points: number; maximum: number }[];
  skills: { skill: string; kind: string; status: "matched" | "partial" | "missing"; evidence: string }[];
};
export type Job = {
  id: string; status: JobStatus; data: JobData | null; confirmed: boolean; unverified: string[];
  extraction: TaskState; matches: Match[];
};
export type JobItem = {
  id: string; title: string; company: string; status: JobStatus; score: number | null; missing: string[];
};

const job = async (path: string, method = "GET", body?: unknown): Promise<Job> =>
  (await call(`jobs${path}`, method, body)).json();
export const listJobs = async (): Promise<JobItem[]> => (await call("jobs")).json();
export const createJob = (text: string) => job("", "POST", { text });
export const getJob = (id: string) => job(`/${id}`);
export const saveJob = (id: string, data: JobData) => job(`/${id}`, "PUT", data);
export const retryJob = (id: string) => job(`/${id}/retry`, "POST");
export const setJobStatus = (id: string, status: JobStatus) => job(`/${id}/status`, "POST", { status });
export const matchJob = (id: string, version_id: string, years: number) =>
  job(`/${id}/match`, "POST", { version_id, years });
export const deleteJob = async (id: string) => void (await call(`jobs/${id}`, "DELETE"));

export type Citation = { file: string; page: number; excerpt: string };
export type Collection = {
  id: string; name: string;
  documents: { id: string; file_id: string; name: string; status: string; error: string | null }[];
  messages: {
    id: string; question: string; answer: string | null; citations: Citation[];
    status: string; error: string | null;
  }[];
};
const collection = async (path: string, method = "GET", body?: unknown): Promise<Collection> =>
  (await call(`collections${path}`, method, body)).json();
export const listCollections = async (): Promise<{ id: string; name: string }[]> =>
  (await call("collections")).json();
export const createCollection = (name: string) => collection("", "POST", { name });
export const getCollection = (id: string) => collection(`/${id}`);
export const deleteCollection = async (id: string) => void (await call(`collections/${id}`, "DELETE"));
export const addDocument = (id: string, file_id: string) =>
  collection(`/${id}/documents`, "POST", { file_id });
export const retryDocument = (id: string, documentId: string) =>
  collection(`/${id}/documents/${documentId}/retry`, "POST");
export const removeDocument = async (id: string, documentId: string) =>
  void (await call(`collections/${id}/documents/${documentId}`, "DELETE"));
export const askQuestion = (id: string, question: string) =>
  collection(`/${id}/questions`, "POST", { question });

export type Feedback = {
  quote: string; strengths: string; improvements: string; strong_answer?: string;
  relevance: number; correctness: number; structure: number; specificity: number;
};
export type Interview = {
  id: string; job_title: string; kind: string; status: "preparing" | "failed" | "active" | "completed";
  waiting: boolean; error: string | null; current_question_id: string | null;
  questions: {
    id: string; category: string; text: string; follow_up: boolean;
    answer: string | null; feedback: Feedback | null;
  }[];
  report: { answered: number; overall: number; focus_on: string; averages: Record<string, number> } | null;
};
export type InterviewItem = {
  id: string; job_title: string; kind: string; status: string; overall: number | null; created_at: string;
};
const interview = async (path: string, method = "GET", body?: unknown): Promise<Interview> =>
  (await call(`interviews${path}`, method, body)).json();
export const listInterviews = async (): Promise<InterviewItem[]> => (await call("interviews")).json();
export const createInterview = (job_id: string, version_id: string, kind: string) =>
  interview("", "POST", { job_id, version_id, kind });
export const getInterview = (id: string) => interview(`/${id}`);
export const answerQuestion = (id: string, questionId: string, answer: string) =>
  interview(`/${id}/questions/${questionId}/answer`, "POST", { answer });
export const retryInterview = (id: string) => interview(`/${id}/retry`, "POST");
export const finishInterview = (id: string) => interview(`/${id}/finish`, "POST");
export const deleteInterview = async (id: string) => void (await call(`interviews/${id}`, "DELETE"));

export type Goal = {
  id: string; target_role: string; hours_per_week: number; deadline: string; extra_skills: string[];
  progress: number; hours_left: number; over_deadline: number;
  planning: { status: string; error: string | null } | null;
  items: {
    id: string; skill: string; hours: number; week: number | null; reason: string; url: string;
    tasks: string[]; tailored: boolean; done: boolean;
  }[];
};
export type GoalInput = Pick<Goal, "target_role" | "hours_per_week" | "deadline" | "extra_skills">;
export type Dashboard = {
  files: number; resume_score: number | null; jobs: Record<string, number>; best_match: number | null;
  interviews: number; latest_interview: number | null;
  goals: { target_role: string; progress: number }[];
  profile: { have: string[]; gaps: { skill: string; jobs: number }[] };
};
const goalCall = async (path: string, method = "GET", body?: unknown): Promise<Goal> =>
  (await call(`career/goals${path}`, method, body)).json();
export const dashboard = async (): Promise<Dashboard> => (await call("career/dashboard")).json();
export const listGoals = async (): Promise<Goal[]> => (await call("career/goals")).json();
export const createGoal = (input: GoalInput) => goalCall("", "POST", input);
export const getGoal = (id: string) => goalCall(`/${id}`);
export const replanGoal = (id: string, input: GoalInput) => goalCall(`/${id}/replan`, "POST", input);
export const setDone = (id: string, itemId: string, done: boolean) =>
  goalCall(`/${id}/items/${itemId}`, "POST", { done });
export const deleteGoal = async (id: string) => void (await call(`career/goals/${id}`, "DELETE"));
