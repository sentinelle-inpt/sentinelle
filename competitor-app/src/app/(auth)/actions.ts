"use server";

import { redirect } from "next/navigation";
import { checkPassword, closeSession, openSession, register } from "@/lib/auth";

export type AuthState = { email?: string; errors: { email?: string; password?: string } };

function read(form: FormData) {
  return { email: String(form.get("email") ?? "").trim().toLowerCase(), password: String(form.get("password") ?? "") };
}

export async function signUp(_: AuthState, form: FormData): Promise<AuthState> {
  const { email, password } = read(form), errors: AuthState["errors"] = {};
  if (!/^[^\s@]+@[^\s@]+$/.test(email)) errors.email = "Enter an email, such as name@your-site.com.";
  if (password.length < 8) errors.password = "Use at least 8 characters.";
  if (password.length > 200) errors.password = "Use at most 200 characters.";
  if (Object.keys(errors).length) return { email, errors };
  const user = await register(email, password);
  if (!user) return { email, errors: { email: "This email already has an account. Log in instead." } };
  await openSession(user);
  redirect("/setup");
}

export async function logIn(_: AuthState, form: FormData): Promise<AuthState> {
  const { email, password } = read(form);
  const user = password.length <= 200 ? await checkPassword(email, password) : null;
  if (!user) return { email, errors: { password: "The email or password is not right. Check both and try again." } };
  await openSession(user);
  redirect("/");
}

export async function logOut() {
  await closeSession();
  redirect("/login");
}
