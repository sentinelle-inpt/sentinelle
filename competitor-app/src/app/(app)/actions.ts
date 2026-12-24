"use server";

import { redirect } from "next/navigation";
import { requireBusiness } from "@/lib/auth";
import { competitorsOf } from "@/lib/db";
import { resumeScan, startScan } from "@/lib/scan-job";

export async function scanAgain() {
  const b = await requireBusiness();
  if (!competitorsOf(b.id).some((c) => c.status === "confirmed")) redirect("/setup");
  startScan(b);
  redirect("/");
}

export async function retryScan() {
  resumeScan(await requireBusiness());
  redirect("/");
}
