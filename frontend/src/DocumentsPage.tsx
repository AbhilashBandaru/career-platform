import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  addDocument, askQuestion, createCollection, deleteCollection, getCollection, listCollections,
  listFiles, removeDocument, retryDocument, type Collection, type FileItem,
} from "./api";

const pending = (status: string) => status === "queued" || status === "running";

export default function DocumentsPage() {
  const [all, setAll] = useState<{ id: string; name: string }[]>([]);
  const [files, setFiles] = useState<FileItem[]>([]);
  const [open, setOpen] = useState<Collection | null>(null);
  const [name, setName] = useState("");
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");

  const run = useCallback(async (action: () => Promise<Collection | void>) => {
    setError("");
    try {
      const result = await action();
      if (result) setOpen(result);
      const [collections, stored] = await Promise.all([listCollections(), listFiles()]);
      setAll(collections);
      setFiles(stored.filter((f) => f.status === "succeeded"));
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    void run(async () => {});
  }, [run]);

  const waitingId = open && [...open.documents, ...open.messages].some((i) => pending(i.status)) ? open.id : null;
  useEffect(() => {
    if (!waitingId) return;
    const timer = setInterval(() => void run(() => getCollection(waitingId)), 3000);
    return () => clearInterval(timer);
  }, [waitingId, run]);

  function create(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      const made = await createCollection(name);
      setName("");
      return made;
    });
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    if (!open) return;
    void run(async () => {
      const result = await askQuestion(open.id, question);
      setQuestion("");
      return result;
    });
  }

  const unused = files.filter((f) => !open?.documents.some((d) => d.file_id === f.id));

  return (
    <section>
      <h1>Documents</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={create}>
        <label>New collection name
          <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <button>Create collection</button>
      </form>
      <div className="actions">
        {all.map((c) => (
          <button key={c.id} onClick={() => void run(() => getCollection(c.id))}>{c.name}</button>
        ))}
      </div>

      {open && (
        <>
          <h2>{open.name}</h2>
          <button className="danger" onClick={() => void run(async () => {
            await deleteCollection(open.id);
            setOpen(null);
          })}>Delete this collection</button>
          <label>Add a ready file
            <select value="" onChange={(e) => void run(() => addDocument(open.id, e.target.value))}>
              <option value="" disabled>{unused.length ? "Choose a file" : "Upload files under Files first"}</option>
              {unused.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
            </select>
          </label>
          <ul>
            {open.documents.map((d) => (
              <li key={d.id}>
                <strong>{d.name}</strong>
                <span>{pending(d.status) ? "Preparing…" : d.status === "succeeded" ? "Ready" : `Failed: ${d.error}`}</span>
                <div className="actions">
                  {d.status === "failed" && (
                    <button onClick={() => void run(() => retryDocument(open.id, d.id))}>Retry</button>
                  )}
                  <button className="danger" aria-label={`Remove ${d.name}`} onClick={() => void run(async () => {
                    await removeDocument(open.id, d.id);
                    return getCollection(open.id);
                  })}>Remove</button>
                </div>
              </li>
            ))}
          </ul>

          <form onSubmit={ask}>
            <label>Ask about these documents
              <input required minLength={3} maxLength={500} value={question}
                onChange={(e) => setQuestion(e.target.value)} />
            </label>
            <button>Ask</button>
          </form>
          <ul>
            {open.messages.map((m) => (
              <li key={m.id}>
                <strong>{m.question}</strong>
                {pending(m.status) && <span role="status">Searching and writing…</span>}
                {m.status === "failed" && <span role="alert">{m.error}</span>}
                {m.answer && <span>{m.answer}</span>}
                {m.citations.map((c, i) => (
                  <details key={i}>
                    <summary>Source: {c.file}, page {c.page}</summary>
                    <p>{c.excerpt}</p>
                  </details>
                ))}
              </li>
            ))}
          </ul>
          <p>Open each source to check the answer. The AI can still misread a passage.</p>
        </>
      )}
    </section>
  );
}
