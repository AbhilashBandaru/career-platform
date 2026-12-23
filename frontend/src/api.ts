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
