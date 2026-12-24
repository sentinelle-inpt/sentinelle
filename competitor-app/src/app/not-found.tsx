import Link from "next/link";

export default function NotFound() {
  return <main id="main" className="mx-auto max-w-3xl px-4 py-16"><h1>Page Not Found</h1><p className="mt-3">This page does not exist, or it belongs to an older scan. <Link href="/">Open the Comparison</Link></p></main>;
}
