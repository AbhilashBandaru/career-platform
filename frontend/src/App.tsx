import { useEffect, useState } from "react";
import AccountPage from "./AccountPage";
import { ApiError, currentAccount, logout, type Account } from "./api";
import SignIn from "./SignIn";
import StatusPanel from "./StatusPanel";

export default function App() {
  const [account, setAccount] = useState<Account | null>(null);
  const [checking, setChecking] = useState(true);
  const [page, setPage] = useState<"dashboard" | "account">("dashboard");
  const [error, setError] = useState("");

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
      <nav aria-label="Main">
        <strong>Career Intelligence</strong>
        {(["dashboard", "account"] as const).map((name) => (
          <button key={name} aria-current={page === name ? "page" : undefined}
            onClick={() => setPage(name)}>
            {name === "dashboard" ? "Dashboard" : "Account"}
          </button>
        ))}
        <button onClick={() => void signOut()}>Sign out</button>
      </nav>
      <main>
        {error && <p role="alert">{error}</p>}
        {page === "dashboard" ? <StatusPanel /> : <AccountPage account={account} onDeleted={leave} />}
      </main>
    </div>
  );
}
