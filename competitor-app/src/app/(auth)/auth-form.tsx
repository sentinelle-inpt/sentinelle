"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef } from "react";
import { Submit } from "../form-ui";
import { logIn, signUp } from "./actions";

export function AuthForm({ isNew }: { isNew: boolean }) {
  const [state, action] = useActionState(isNew ? signUp : logIn, { errors: {} });
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => { form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus(); }, [state]);
  return (
    <main id="main" className="mx-auto max-w-sm px-4 py-16">
      <p className="muted mb-2">Competitor Comparison</p>
      <h1>{isNew ? "Create Your Account" : "Log In"}</h1>
      <form ref={form} action={action} noValidate className="mt-8 grid gap-5">
        <div>
          <label htmlFor="email" className="font-medium">Email</label>
          <input id="email" name="email" type="email" className="input" autoComplete="username" spellCheck={false} defaultValue={state.email}
            aria-invalid={!!state.errors.email} aria-describedby={state.errors.email ? "email-error" : undefined} />
          {state.errors.email && <p id="email-error" role="alert" className="error mt-1 text-sm">{state.errors.email}</p>}
        </div>
        <div>
          <label htmlFor="password" className="font-medium">Password</label>
          {isNew && <p id="password-hint" className="muted text-sm">At least 8 characters. It can’t be recovered if you forget it.</p>}
          <input id="password" name="password" type="password" className="input" autoComplete={isNew ? "new-password" : "current-password"}
            aria-invalid={!!state.errors.password} aria-describedby={state.errors.password ? "password-error" : isNew ? "password-hint" : undefined} />
          {state.errors.password && <p id="password-error" role="alert" className="error mt-1 text-sm">{state.errors.password}</p>}
        </div>
        <div><Submit primary>{isNew ? "Create Account" : "Log In"}</Submit></div>
      </form>
      <p className="mt-6">{isNew ? <>Already have an account? <Link href="/login">Log In</Link></> : <>No account yet? <Link href="/register">Create an Account</Link></>}</p>
    </main>
  );
}
