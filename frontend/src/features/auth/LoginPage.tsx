// Login and registration (owner: M2). Boudli's two-panel layout.
import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { api, token } from "../../api/client";
import { LanguageMenu, ThemeMenu } from "../../app/Shell";
import Wordmark from "../../app/Wordmark";
import "../../app/archive.css";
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
    `-mb-px border-b-2 pb-3 ${isActive ? "border-brand text-foreground" : "border-transparent text-muted-foreground hover:text-foreground"}`;
  return (
    <main className="grid min-h-screen content-start lg:grid-cols-[1.1fr_1fr] lg:content-stretch">
      <div className="flex items-center justify-between gap-8 p-6 lg:flex-col lg:items-stretch lg:p-12">
        <Link to="/"><Wordmark /></Link>
        <div aria-hidden className="authCover art0 !m-0 !w-24 lg:!m-auto lg:!w-[min(100%,62svh)]" />
      </div>
      <div className="grid content-center border-t p-6 sm:p-12 lg:border-s lg:border-t-0 xl:p-24">
        <div className="mb-6 flex justify-end"><LanguageMenu /><ThemeMenu /></div>
        <nav aria-label={t("nav.account")} className="mb-10 flex gap-6 border-b font-mono text-sm">
          <NavLink to="/login" className={route}>{t("login.submit")}</NavLink>
          <NavLink to="/register" className={route}>{t("login.create")}</NavLink>
        </nav>
        <form onSubmit={submit} className="w-full max-w-lg space-y-5">
          <div>
            <h1 className="text-4xl font-semibold lg:text-5xl">{register ? t("login.registerTitle") : t("login.welcome")}</h1>
            <p className="mt-2 text-sm text-muted-foreground">{t("login.tagline")}</p>
          </div>
          {register && <Field label={t("login.fullName")}><Input autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} /></Field>}
          <Field label={t("login.email")}><Input type="email" autoComplete="email" dir="ltr" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label={t("login.password")} hint={register ? t("login.passwordHint") : undefined}>
            <Input type="password" autoComplete={register ? "new-password" : "current-password"} dir="ltr" required minLength={register ? 8 : undefined} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <ErrorBox error={error} />
          <Button type="submit" disabled={busy}>{register ? t("login.create") : t("login.submit")}</Button>
        </form>
      </div>
    </main>
  );
}
