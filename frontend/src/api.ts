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
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken;
  let response: Response;
  try {
    response = await fetch(`/api/v1/auth/${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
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

export const currentAccount = async () => signedIn(await call("me"));
export const register = async (email: string, password: string) =>
  signedIn(await call("register", "POST", { email, password }));
export const login = async (email: string, password: string) =>
  signedIn(await call("login", "POST", { email, password }));
export const logout = async () => void (await call("logout", "POST"));
export const changePassword = async (current_password: string, new_password: string) =>
  void (await call("password", "POST", { current_password, new_password }));
export const exportData = async (): Promise<unknown> => (await call("export")).json();
export const deleteAccount = async (password: string) =>
  void (await call("me", "DELETE", { password }));

export async function fetchHealth(): Promise<Health> {
  const response = await fetch("/api/v1/health");
  // 503 still carries a useful report, so it is not treated as a failure.
  if (!response.ok && response.status !== 503) throw new Error("Unexpected response");
  return response.json();
}
