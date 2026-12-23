import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import { deleteFile, fileText, listFiles, retryFile, uploadFile, type FileItem } from "./api";

const LABEL = { queued: "Waiting", running: "Reading", succeeded: "Ready", failed: "Failed" };

export default function FilesPage() {
  const [files, setFiles] = useState<FileItem[] | null>(null);
  const [preview, setPreview] = useState<{ name: string; pages: string[] } | null>(null);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setFiles(await listFiles());
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const pending = files?.some((f) => f.status === "queued" || f.status === "running") ?? false;
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => void refresh(), 2000);
    return () => clearInterval(timer);
  }, [pending, refresh]);

  async function run(action: () => Promise<void>) {
    setError("");
    try {
      await action();
    } catch (failure) {
      setError((failure as Error).message);
    }
    await refresh();
  }

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const input = event.target;
    const file = input.files?.[0];
    if (!file) return;
    setUploading(true);
    await run(() => uploadFile(file));
    setUploading(false);
    input.value = ""; // lets the same file be chosen again
  }

  return (
    <section>
      <h1>Files</h1>
      <label>
        Upload a PDF, DOCX, TXT or Markdown file (up to 5 MB)
        <input type="file" accept=".pdf,.docx,.txt,.md" disabled={uploading} onChange={choose} />
      </label>
      {uploading && <p role="status">Uploading…</p>}
      {error && <p role="alert">{error}</p>}
      {pending && <p>If a file stays on “Waiting”, check that the worker window is open.</p>}
      {files?.length === 0 && <p>No files yet. Upload your resume to begin.</p>}
      <ul>
        {files?.map((file) => (
          <li key={file.id} className={file.status === "failed" ? "bad" : file.status === "succeeded" ? "good" : ""}>
            <strong>{file.name}</strong>
            <span>{LABEL[file.status]}{file.error && `: ${file.error}`}</span>
            <div className="actions">
              {file.status === "succeeded" && (
                <button onClick={() => void run(async () =>
                  setPreview({ name: file.name, pages: await fileText(file.id) }))}>View text</button>
              )}
              {file.status === "failed" && (
                <button onClick={() => void run(() => retryFile(file.id))}>Retry</button>
              )}
              <button className="danger" aria-label={`Delete ${file.name}`}
                onClick={() => void run(async () => { await deleteFile(file.id); setPreview(null); })}>
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
      {preview && (
        <>
          <h2>Text read from {preview.name}</h2>
          <pre>{preview.pages.join("\n\n")}</pre>
        </>
      )}
    </section>
  );
}
