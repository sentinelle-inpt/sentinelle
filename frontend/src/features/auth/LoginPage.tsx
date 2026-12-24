// Login and registration (owner: P2).
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, token } from "../../api/client";
import { Button, ErrorBox, Field, Input } from "../../components/ui";

export default function LoginPage() {
  const nav = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("demo@sentinelle.ma");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "register") await api.post("/api/auth/register", { email, password, full_name: name });
      token.set((await api.login(email, password)).access_token);
      nav("/");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div>
          <h1 className="text-xl font-semibold">Sentinelle</h1>
          <p className="text-sm text-slate-500">Competitive Intelligence platform</p>
        </div>
        {mode === "register" && <Field label="Full name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>}
        <Field label="Email"><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password" hint={mode === "register" ? "At least 8 characters" : undefined}>
          <Input type="password" required minLength={mode === "register" ? 8 : undefined} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <ErrorBox error={error} />
        <Button type="submit" disabled={busy} className="w-full justify-center">{mode === "login" ? "Log in" : "Create account"}</Button>
        <button type="button" className="w-full text-center text-sm text-indigo-600 hover:underline"
          onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "No account? Register" : "Already registered? Log in"}
        </button>
      </form>
    </div>
  );
}
