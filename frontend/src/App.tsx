import { useEffect, useRef, useState } from "react";
import AccountPage from "./AccountPage";
import CareerPage from "./CareerPage";
import DashboardPage from "./DashboardPage";
import DocumentsPage from "./DocumentsPage";
import FilesPage from "./FilesPage";
import InterviewPage from "./InterviewPage";
import JobsPage from "./JobsPage";
import ResumePage from "./ResumePage";
import { ApiError, currentAccount, logout, type Account } from "./api";
import SignIn from "./SignIn";

const PAGES = { dashboard: "Dashboard", files: "Files", resume: "Resume", jobs: "Jobs", documents: "Documents", interview: "Interview", career: "Career", account: "Account" };
type Page = keyof typeof PAGES;

export default function App() {
  const [account, setAccount] = useState<Account | null>(null);
  const [checking, setChecking] = useState(true);
  const [page, setPage] = useState<Page>("dashboard");
  const [error, setError] = useState("");
  const main = useRef<HTMLElement>(null);
  const visited = useRef(false);

  // Screen readers and keyboard users are taken to the new page's content.
  useEffect(() => {
    if (!account) {
      visited.current = false;
      return;
    }
    document.title = `${PAGES[page]} - Career Intelligence`;
    if (visited.current) main.current?.focus();
    visited.current = true;
  }, [page, account]);

  useEffect(() => {
    currentAccount()
      .then(setAccount)
      .catch((failure: ApiError) => {
        if (failure.status !== 401) setError(failure.message);
      })
      .finally(() => setChecking(false));
  }, []);

  function leave() {
    setAccount(null);
    setPage("dashboard");
    setError("");
  }

  async function signOut() {
    try {
      await logout();
      leave();
    } catch (failure) {
      // A 401 means the session already ended.
      if ((failure as ApiError).status === 401) leave();
      else setError((failure as Error).message);
    }
  }

  if (checking) return <p className="narrow" role="status">Loading…</p>;
  if (!account) {
    return (
      <>
        {error && <p className="narrow" role="alert">{error}</p>}
        <SignIn onSignedIn={(signedIn) => { setError(""); setAccount(signedIn); }} />
      </>
    );
  }

  return (
    <div className="shell">
      <a className="skip" href="#content">Skip to content</a>
      <nav aria-label="Main">
        <strong>Career Intelligence</strong>
        {(Object.keys(PAGES) as Page[]).map((name) => (
          <button key={name} aria-current={page === name ? "page" : undefined}
            onClick={() => setPage(name)}>
            {PAGES[name]}
          </button>
        ))}
        <button onClick={() => void signOut()}>Sign out</button>
      </nav>
      <main id="content" ref={main} tabIndex={-1}>
        {error && <p role="alert">{error}</p>}
        {page === "dashboard" && <DashboardPage />}
        {page === "career" && <CareerPage />}
        {page === "files" && <FilesPage />}
        {page === "resume" && <ResumePage />}
        {page === "jobs" && <JobsPage />}
        {page === "documents" && <DocumentsPage />}
        {page === "interview" && <InterviewPage />}
        {page === "account" && <AccountPage account={account} onDeleted={leave} />}
      </main>
    </div>
  );
}
