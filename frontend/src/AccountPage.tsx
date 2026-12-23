import { useState, type FormEvent } from "react";
import { changePassword, deleteAccount, exportData, type Account } from "./api";

export default function AccountPage({ account, onDeleted }: { account: Account; onDeleted: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function run(action: () => Promise<void>) {
    setMessage("");
    setError("");
    try {
      await action();
    } catch (failure) {
      setError((failure as Error).message);
    }
  }

  const submitPassword = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      await changePassword(current, next);
      setCurrent("");
      setNext("");
      setMessage("Password changed. Other devices were signed out.");
    });
  };

  const submitDelete = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      await deleteAccount(confirmPassword);
      onDeleted();
    });
  };

  const download = () =>
    run(async () => {
      const text = JSON.stringify(await exportData(), null, 2);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      link.download = "my-career-data.json";
      link.click();
      URL.revokeObjectURL(link.href);
    });

  return (
    <section>
      <h1>Account</h1>
      <p>{account.email}</p>
      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}

      <h2>Change password</h2>
      <form onSubmit={submitPassword}>
        <label>Current password
          <input type="password" required autoComplete="current-password" value={current}
            onChange={(e) => setCurrent(e.target.value)} />
        </label>
        <label>New password (at least 10 characters)
          <input type="password" required minLength={10} maxLength={128} autoComplete="new-password"
            value={next} onChange={(e) => setNext(e.target.value)} />
        </label>
        <button>Change password</button>
      </form>

      <h2>Your data</h2>
      <button onClick={() => void download()}>Download my data</button>

      <h2>Delete account</h2>
      <p>This permanently removes your account and its data.</p>
      <form onSubmit={submitDelete}>
        <label>Enter your password to delete
          <input type="password" required autoComplete="current-password" value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)} />
        </label>
        <button className="danger">Delete my account</button>
      </form>
    </section>
  );
}
