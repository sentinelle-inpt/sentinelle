// Login and registration (owner: M2).
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api, token } from "../../api/client";
import { LanguageMenu, ThemeMenu } from "../../app/Shell";
import { Button, ErrorBox, Field, Input } from "../../components/ui";

export default function LoginPage() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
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
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="fixed end-4 top-4 flex"><LanguageMenu /><ThemeMenu /></div>
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div>
          <h1 className="text-xl font-semibold">Sentinelle</h1>
          <p className="text-sm text-muted-foreground">{t("login.tagline")}</p>
        </div>
        {mode === "register" && <Field label={t("login.fullName")}><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>}
        <Field label={t("login.email")}><Input type="email" autoComplete="email" dir="ltr" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label={t("login.password")} hint={mode === "register" ? t("login.passwordHint") : undefined}>
          <Input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} dir="ltr" required minLength={mode === "register" ? 8 : undefined} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <ErrorBox error={error} />
        <Button type="submit" disabled={busy} className="w-full justify-center">{mode === "login" ? t("login.submit") : t("login.create")}</Button>
        <button type="button" className="w-full text-center text-sm text-primary hover:underline"
          onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? t("login.toRegister") : t("login.toLogin")}
        </button>
      </form>
    </main>
  );
}
