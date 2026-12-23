export type Check = { ok: boolean; message: string };
export type Health = { status: "ok" | "degraded" | "down"; database: Check; ai_model: Check };

export async function fetchHealth(): Promise<Health> {
  const response = await fetch("/api/v1/health");
  // 503 still carries a useful report, so it is not treated as a failure.
  if (!response.ok && response.status !== 503) throw new Error("Unexpected response");
  return response.json();
}
