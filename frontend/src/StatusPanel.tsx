import { useCallback, useEffect, useState } from "react";
import { fetchHealth, type Health } from "./api";

const SUMMARY = {
  ok: "Everything is ready.",
  degraded: "The app runs, but AI features are not ready.",
  down: "The app cannot store data yet.",
};

export default function StatusPanel() {
  const [health, setHealth] = useState<Health | null>(null);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setHealth(await fetchHealth());
      setFailed(false);
    } catch {
      setHealth(null);
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <section>
      <h1>System status</h1>
      <p role="status">
        {loading
          ? "Checking your setup…"
          : failed
            ? "The backend is not responding. Run scripts\\start.ps1, then check again."
            : health && SUMMARY[health.status]}
      </p>
      {health && (
        <ul>
          {([["Database", health.database], ["AI model", health.ai_model]] as const).map(
            ([label, check]) => (
              <li key={label} className={check.ok ? "good" : "bad"}>
                <strong>{label}: {check.ok ? "ready" : "not ready"}</strong>
                <span>{check.message}</span>
              </li>
            ),
          )}
        </ul>
      )}
      <button onClick={() => void load()} disabled={loading}>Check again</button>
    </section>
  );
}
