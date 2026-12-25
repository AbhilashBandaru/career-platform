import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  answerQuestion, createInterview, deleteInterview, finishInterview, getInterview, listInterviews,
  listJobs, listResumes, retryInterview, type Interview, type InterviewItem,
} from "./api";

type Option = { id: string; label: string };
const CRITERIA = ["relevance", "correctness", "structure", "specificity"] as const;

export default function InterviewPage() {
  const [sessions, setSessions] = useState<InterviewItem[]>([]);
  const [jobs, setJobs] = useState<Option[]>([]);
  const [versions, setVersions] = useState<Option[]>([]);
  const [open, setOpen] = useState<Interview | null>(null);
  const [jobId, setJobId] = useState("");
  const [versionId, setVersionId] = useState("");
  const [kind, setKind] = useState("mixed");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  const run = useCallback(async (action: () => Promise<Interview | void>) => {
    setError("");
    try {
      const result = await action();
      if (result) setOpen(result);
      const [allSessions, allJobs, resumes] = await Promise.all([listInterviews(), listJobs(), listResumes()]);
      setSessions(allSessions);
      setJobs(allJobs.map((j) => ({ id: j.id, label: `${j.title} ${j.company}` })));
      setVersions(resumes.flatMap((r) => r.versions.filter((v) => v.confirmed)
        .map((v) => ({ id: v.id, label: `${r.title}, version ${v.number}` }))));
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    void run(async () => {});
  }, [run]);

  const waitingId = open && (open.status === "preparing" || open.waiting) ? open.id : null;
  useEffect(() => {
    if (!waitingId) return;
    const timer = setInterval(() => void run(() => getInterview(waitingId)), 3000);
    return () => clearInterval(timer);
  }, [waitingId, run]);

  const job = jobs.some((j) => j.id === jobId) ? jobId : (jobs[0]?.id ?? "");
  const version = versions.some((v) => v.id === versionId) ? versionId : (versions[0]?.id ?? "");

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!open?.current_question_id) return;
    setSending(true);
    await run(async () => {
      const result = await answerQuestion(open.id, open.current_question_id!, answer);
      setAnswer(""); // kept on screen if sending fails
      return result;
    });
    setSending(false);
  }

  const picker = (label: string, value: string, set: (v: string) => void, options: Option[]) => (
    <label>{label}
      <select value={value} onChange={(e) => set(e.target.value)}>
        {options.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
      </select>
    </label>
  );

  return (
    <section>
      <h1>Interview practice</h1>
      {error && <p role="alert">{error}</p>}
      {!job || !version ? <p>Save a reviewed job and resume first.</p> : (
        <>
          {picker("Job", job, setJobId, jobs)}
          {picker("Resume version", version, setVersionId, versions)}
          {picker("Type", kind, setKind, [
            { id: "mixed", label: "Mixed" }, { id: "technical", label: "Technical" },
            { id: "behavioural", label: "Behavioural" }, { id: "project", label: "Project" },
          ])}
          <button onClick={() => void run(() => createInterview(job, version, kind))}>Start interview</button>
        </>
      )}

      <ul>
        {sessions.map((s) => (
          <li key={s.id}>
            <strong>{s.job_title} ({s.kind})</strong>
            <span>{s.status}{s.overall !== null && `, ${s.overall}/5`}</span>
            <div className="actions">
              <button onClick={() => void run(() => getInterview(s.id))}>
                {s.status === "completed" ? "Review" : "Resume"}
              </button>
              <button className="danger" aria-label={`Delete interview ${s.job_title}`}
                onClick={() => void run(async () => { await deleteInterview(s.id); setOpen(null); })}>Delete</button>
            </div>
          </li>
        ))}
      </ul>

      {open && (
        <>
          <h2>{open.job_title}</h2>
          {open.status === "preparing" && <p role="status">Writing your questions…</p>}
          {open.error && (
            <>
              <p role="alert">{open.error}</p>
              <button onClick={() => void run(() => retryInterview(open.id))}>Retry</button>
            </>
          )}
          {open.report && (
            <>
              <h2>Report: {open.report.overall}/5</h2>
              <p>Work on {open.report.focus_on} first. {open.report.answered} answers assessed.</p>
              <ul>{CRITERIA.map((c) => <li key={c}>{c}: {open.report!.averages[c]}/5</li>)}</ul>
            </>
          )}
          <ul>
            {open.questions.map((q) => (
              <li key={q.id}>
                <strong>{q.follow_up ? "Follow-up" : q.category}: {q.text}</strong>
                {q.answer && <span>Your answer: {q.answer}</span>}
                {q.feedback && (
                  <>
                    <span>{CRITERIA.map((c) => `${c} ${q.feedback![c]}`).join(", ")} (out of 5)</span>
                    {q.feedback.quote && <span>You said: “{q.feedback.quote}”</span>}
                    {q.feedback.strengths && <span>Good: {q.feedback.strengths}</span>}
                    <span>Improve: {q.feedback.improvements}</span>
                    {q.feedback.strong_answer && <span>A strong answer covers: {q.feedback.strong_answer}</span>}
                  </>
                )}
              </li>
            ))}
          </ul>
          {open.waiting && <p role="status">Reading your answer…</p>}
          {open.current_question_id && (
            <form onSubmit={send}>
              <label>Your answer
                <textarea rows={6} required maxLength={4000} value={answer}
                  onChange={(e) => setAnswer(e.target.value)} />
              </label>
              <button disabled={sending}>Send answer</button>
            </form>
          )}
          {open.status === "active" && !open.waiting && (
            <button className="plain" onClick={() => void run(() => finishInterview(open.id))}>
              Finish early
            </button>
          )}
          <p>Scores are practice guidance from an AI, not a hiring prediction.</p>
        </>
      )}
    </section>
  );
}
