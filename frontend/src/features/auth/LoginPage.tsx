// Login and registration (owner: M2).
import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { api, token } from "../../api/client";
import { LanguageMenu, ThemeMenu } from "../../app/Shell";
import Wordmark from "../../app/Wordmark";
import { Button, ErrorBox, Field, Input } from "../../components/ui";

export default function LoginPage({ register = false }: { register?: boolean }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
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
      if (register) await api.post("/api/auth/register", { email, password, full_name: name });
      token.set((await api.login(email, password)).access_token);
      qc.clear();                              // nothing of a previous account stays on screen
      nav("/");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  const route = ({ isActive }: { isActive: boolean }) =>
    `flex-1 rounded-md px-3 py-1.5 text-center text-sm ${isActive ? "bg-card font-medium text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground"}`;
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-6">
      <div className="flex w-full max-w-md items-center justify-between">
        <Link to="/"><Wordmark /></Link>
        <div className="flex"><LanguageMenu /><ThemeMenu /></div>
      </div>
      <div className="w-full max-w-md rounded-xl border bg-card p-6 shadow-xs sm:p-8">
        <nav aria-label={t("nav.account")} className="mb-6 flex gap-1 rounded-lg bg-muted p-1">
          <NavLink to="/login" className={route}>{t("login.submit")}</NavLink>
          <NavLink to="/register" className={route}>{t("login.create")}</NavLink>
        </nav>
        <form onSubmit={submit} className="space-y-5">
          <div>
            <h1 className="text-2xl font-semibold">{register ? t("login.registerTitle") : t("login.welcome")}</h1>
            <p className="mt-2 text-sm text-muted-foreground">{t("login.tagline")}</p>
          </div>
          {register && <Field label={t("login.fullName")}><Input autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} /></Field>}
          <Field label={t("login.email")}><Input type="email" autoComplete="email" dir="ltr" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label={t("login.password")} hint={register ? t("login.passwordHint") : undefined}>
            <Input type="password" autoComplete={register ? "new-password" : "current-password"} dir="ltr" required minLength={register ? 8 : undefined} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <ErrorBox error={error} />
          <Button type="submit" disabled={busy} className="w-full">{register ? t("login.create") : t("login.submit")}</Button>
        </form>
      </div>
    </main>
  );
}
