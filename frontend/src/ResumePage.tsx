import { useCallback, useEffect, useState } from "react";
import {
  createResume, decide, deleteResume, getVersion, listFiles, listResumes, saveVersion, versionAction,
  type FileItem, type ResumeItem, type Version,
} from "./api";
import ResumeForm from "./ResumeForm";

const busy = (job: Version["extraction"]) => job?.status === "queued" || job?.status === "running";

export default function ResumePage() {
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [files, setFiles] = useState<FileItem[]>([]);
  const [version, setVersion] = useState<Version | null>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    const [allResumes, allFiles] = await Promise.all([listResumes(), listFiles()]);
    setResumes(allResumes);
    setFiles(allFiles.filter((f) => f.status === "succeeded"));
  }, []);

  const run = useCallback(async (action: () => Promise<Version | void>) => {
    setError("");
    try {
      const result = await action();
      if (result) setVersion(result);
      await refresh();
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, [refresh]);

  useEffect(() => {
    void run(async () => {});
  }, [run]);

  const waiting = version && (busy(version.extraction) || busy(version.suggestions));
  const waitingId = waiting ? version.id : null;
  useEffect(() => {
    if (!waitingId) return;
    const timer = setInterval(() => void run(() => getVersion(waitingId)), 3000);
    return () => clearInterval(timer);
  }, [waitingId, run]);

  const unused = files.filter((f) => !resumes.some((r) => r.file_id === f.id));
  const accepted = version?.findings.some((f) => f.decision === "accepted");

  return (
    <section>
      <h1>Resume</h1>
      {error && <p role="alert">{error}</p>}

      <label>
        Analyse a ready file
        <select value="" onChange={(e) => void run(() => createResume(e.target.value))}>
          <option value="" disabled>{unused.length ? "Choose a file" : "Upload a resume under Files first"}</option>
          {unused.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
        </select>
      </label>

      <ul>
        {resumes.map((resume) => (
          <li key={resume.id}>
            <strong>{resume.title}</strong>
            <div className="actions">
              {resume.versions.map((v) => (
                <button key={v.id} onClick={() => void run(() => getVersion(v.id))}>
                  Version {v.number}{v.score !== null && ` (${v.score}/100)`}
                </button>
              ))}
              <button className="danger" aria-label={`Delete resume ${resume.title}`}
                onClick={() => void run(async () => { await deleteResume(resume.id); setVersion(null); })}>
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>

      {version && (
        <>
          <h2>Version {version.number}{version.confirmed ? "" : " (not reviewed)"}</h2>
          {busy(version.extraction) && <p role="status">The AI is reading your resume. This can take a minute.</p>}
          {version.extraction?.status === "failed" && !version.data && (
            <>
              <p role="alert">{version.extraction.error}</p>
              <button onClick={() => void run(() => versionAction(version.id, "retry"))}>Retry</button>
            </>
          )}
          {version.data && (
            <>
              <p>Check every field against your resume. The AI can make mistakes.</p>
              {version.unverified.length > 0 && (
                <p role="alert">Not found word for word in your file, check these: {version.unverified.join("; ")}</p>
              )}
              <ResumeForm key={version.id} data={version.data}
                onSave={(data) => void run(() => saveVersion(version.id, data))} />
            </>
          )}
          {version.confirmed && (
            <button onClick={() => void run(() => versionAction(version.id, "analyse"))}>
              Analyse saved version
            </button>
          )}
          {version.score !== null && (
            <>
              <h2>Quality score: {version.score}/100</h2>
              <p>Based on fixed rules. It is not an employer’s screening score.</p>
              <ul>{version.rules.map((r) => <li key={r.rule}>{r.rule}: {r.points}/{r.maximum}</li>)}</ul>
              <h2>What to improve</h2>
              <ul>
                {version.findings.map((f) => (
                  <li key={f.id}>
                    <strong>{f.rule}</strong>
                    <span>{f.message}</span>
                    {f.evidence && <span>Your line: “{f.evidence}”</span>}
                    {f.suggestion && (
                      <>
                        <span>Suggestion: “{f.suggestion}” ({f.decision})</span>
                        <div className="actions">
                          <button onClick={() => void run(() => decide(f.id, "accepted"))}>Accept</button>
                          <button onClick={() => void run(() => decide(f.id, "rejected"))}>Reject</button>
                        </div>
                      </>
                    )}
                  </li>
                ))}
              </ul>
              {busy(version.suggestions) && <p role="status">Writing suggestions…</p>}
              {version.suggestions?.status === "failed" && <p role="alert">{version.suggestions.error}</p>}
              <div className="actions">
                <button disabled={busy(version.suggestions)}
                  onClick={() => void run(() => versionAction(version.id, "suggest"))}>
                  Suggest better wording
                </button>
                {accepted && (
                  <button onClick={() => void run(() => versionAction(version.id, "apply"))}>
                    Create new version with accepted changes
                  </button>
                )}
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}
