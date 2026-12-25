import { useEffect, useState } from "react";
import { dashboard, type Dashboard } from "./api";
import StatusPanel from "./StatusPanel";

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    dashboard().then(setData).catch((failure: Error) => setError(failure.message));
  }, []);

  const jobs = data ? Object.entries(data.jobs).map(([status, count]) => `${count} ${status}`).join(", ") : "";

  return (
    <section>
      <h1>Dashboard</h1>
      {error && <p role="alert">{error}</p>}
      {data && (
        <>
          <ul>
            <li><strong>Files</strong><span>{data.files}</span></li>
            <li><strong>Resume quality</strong>
              <span>{data.resume_score === null ? "Not analysed yet" : `${data.resume_score}/100`}</span></li>
            <li><strong>Jobs</strong><span>{jobs || "None yet"}
              {data.best_match !== null && `. Best match ${data.best_match}/100`}</span></li>
            <li><strong>Interview practice</strong><span>
              {data.latest_interview === null ? "No finished interview yet"
                : `Latest ${data.latest_interview}/5 (${data.interviews} finished)`}</span></li>
            <li><strong>Roadmaps</strong><span>
              {data.goals.map((g) => `${g.target_role}: ${g.progress}%`).join(", ") || "None yet"}</span></li>
          </ul>
          <h2>Skill profile</h2>
          <p>From your resume: {data.profile.have.join(", ") || "save a reviewed resume first"}</p>
          <p>Gaps from matched jobs: {data.profile.gaps.map((g) => `${g.skill} (${g.jobs})`).join(", ") || "none"}</p>
        </>
      )}
      <StatusPanel />
    </section>
  );
}
