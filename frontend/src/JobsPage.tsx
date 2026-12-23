import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  createJob, deleteJob, getJob, listJobs, listResumes, matchJob, retryJob, saveJob, setJobStatus,
  type Job, type JobItem, type JobStatus, type ResumeItem,
} from "./api";
import JobForm from "./JobForm";

const STATUSES: JobStatus[] = ["saved", "applied", "interviewing", "offer", "rejected"];
const MARK = { matched: "good", partial: "", missing: "bad" };
const busy = (job: Job) => job.extraction?.status === "queued" || job.extraction?.status === "running";

export default function JobsPage() {
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [text, setText] = useState("");
  const [versionId, setVersionId] = useState("");
  const [years, setYears] = useState("0");
  const [error, setError] = useState("");

  const run = useCallback(async (action: () => Promise<Job | void>) => {
    setError("");
    try {
      const result = await action();
      if (result) setJob(result);
      const [allJobs, allResumes] = await Promise.all([listJobs(), listResumes()]);
      setJobs(allJobs);
      setResumes(allResumes);
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    void run(async () => {});
  }, [run]);

  const waitingId = job && busy(job) ? job.id : null;
  useEffect(() => {
    if (!waitingId) return;
    const timer = setInterval(() => void run(() => getJob(waitingId)), 3000);
    return () => clearInterval(timer);
  }, [waitingId, run]);

  const versions = resumes.flatMap((r) =>
    r.versions.filter((v) => v.confirmed).map((v) => ({ id: v.id, label: `${r.title}, version ${v.number}` })));
  const chosen = versions.some((v) => v.id === versionId) ? versionId : (versions[0]?.id ?? "");

  function add(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      const created = await createJob(text);
      setText("");
      return created;
    });
  }

  return (
    <section>
      <h1>Jobs</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={add}>
        <label>Paste a job description
          <textarea rows={6} required minLength={50} maxLength={12000} value={text}
            onChange={(e) => setText(e.target.value)} />
        </label>
        <button>Read this job</button>
      </form>

      {jobs.length > 0 && <h2>Your jobs</h2>}
      <ul>
        {jobs.map((item) => (
          <li key={item.id}>
            <strong>{item.title}{item.company && ` at ${item.company}`}</strong>
            <span>{item.status}, {item.score === null ? "not matched yet" : `best match ${item.score}/100`}</span>
            {item.missing.length > 0 && <span>Missing: {item.missing.join(", ")}</span>}
            <div className="actions">
              <button onClick={() => void run(() => getJob(item.id))}>Open</button>
              <button className="danger" aria-label={`Delete job ${item.title}`}
                onClick={() => void run(async () => { await deleteJob(item.id); setJob(null); })}>Delete</button>
            </div>
          </li>
        ))}
      </ul>

      {job && (
        <>
          <h2>{job.data?.title || "Selected job"}</h2>
          {busy(job) && <p role="status">The AI is reading the job description…</p>}
          {job.extraction?.status === "failed" && !job.data && (
            <>
              <p role="alert">{job.extraction.error}</p>
              <button onClick={() => void run(() => retryJob(job.id))}>Retry</button>
            </>
          )}
          {job.data && (
            <>
              <label>Application status
                <select value={job.status}
                  onChange={(e) => void run(() => setJobStatus(job.id, e.target.value as JobStatus))}>
                  {STATUSES.map((s) => <option key={s}>{s}</option>)}
                </select>
              </label>
              <p>Check the details, then save. Changing them clears old scores.</p>
              {job.unverified.length > 0 && (
                <p role="alert">Not found word for word in the text, check these: {job.unverified.join("; ")}</p>
              )}
              <JobForm key={job.id} data={job.data} onSave={(data) => void run(() => saveJob(job.id, data))} />
            </>
          )}
          {job.confirmed && (
            <>
              <h2>Match with your resume</h2>
              {versions.length === 0 ? <p>Review and save a resume first.</p> : (
                <>
                  <label>Resume version
                    <select value={chosen} onChange={(e) => setVersionId(e.target.value)}>
                      {versions.map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
                    </select>
                  </label>
                  <label>Your years of relevant experience
                    <input type="number" min={0} max={60} step="0.5" value={years}
                      onChange={(e) => setYears(e.target.value)} />
                  </label>
                  <button onClick={() => void run(() => matchJob(job.id, chosen, Number(years) || 0))}>
                    Calculate match
                  </button>
                </>
              )}
              {job.matches.map((match) => (
                <div key={match.version_id}>
                  <h2>{match.score}/100 with {match.resume}, version {match.version}</h2>
                  <p>A practice guide from fixed rules, not an employer’s screening score.</p>
                  <ul>{match.parts.map((p) => <li key={p.part}>{p.part}: {p.points} of {p.maximum}</li>)}</ul>
                  <ul>
                    {match.skills.map((s) => (
                      <li key={s.skill} className={MARK[s.status]}>
                        <strong>{s.skill}: {s.status} ({s.kind})</strong>
                        {s.evidence && <span>{s.evidence}</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </>
          )}
        </>
      )}
    </section>
  );
}
