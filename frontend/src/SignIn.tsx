import { useState, type FormEvent } from "react";
import { login, register, type Account } from "./api";

export default function SignIn({ onSignedIn }: { onSignedIn: (account: Account) => void }) {
  const [creating, setCreating] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onSignedIn(await (creating ? register : login)(email, password));
    } catch (failure) {
      setError((failure as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="narrow">
      <h1>Career Intelligence</h1>
      <p>{creating ? "Create your account on this computer." : "Sign in to continue."}</p>
      <form onSubmit={submit}>
        <label>
          Email
          <input type="email" autoComplete="email" required value={email}
            onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          {creating ? "Password (at least 10 characters)" : "Password"}
          <input type="password" required minLength={creating ? 10 : 1} maxLength={128}
            autoComplete={creating ? "new-password" : "current-password"}
            value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p role="alert">{error}</p>}
        <button disabled={busy}>{creating ? "Create account" : "Sign in"}</button>
      </form>
      <button className="plain" onClick={() => { setCreating(!creating); setError(""); }}>
        {creating ? "I already have an account" : "Create a new account"}
      </button>
    </main>
  );
}
