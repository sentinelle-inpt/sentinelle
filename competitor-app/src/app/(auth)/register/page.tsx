import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { currentUser } from "@/lib/auth";
import { AuthForm } from "../auth-form";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Create Account" };

export default async function Page() {
  if (await currentUser()) redirect("/");
  return <AuthForm isNew={true} />;
}
