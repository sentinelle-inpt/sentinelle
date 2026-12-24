import Link from "next/link";
import { requireUser } from "@/lib/auth";
import { logOut } from "../(auth)/actions";
import { Submit } from "../form-ui";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const user = await requireUser();
  return (
    <>
      <header className="no-print border-b">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-2 sm:px-6">
          <Link href="/" className="font-semibold no-underline">Competitor Comparison</Link>
          <details className="relative">
            <summary className="btn list-none">Menu</summary>
            <div className="menu">
              <p className="muted truncate px-3 py-2 text-sm" translate="no">{user.email}</p>
              <Link href="/setup" className="menu-item">Business & Competitors</Link>
              <form action={logOut}><Submit plain>Log Out</Submit></form>
            </div>
          </details>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-10 sm:px-6">{children}</main>
    </>
  );
}
