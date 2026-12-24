// Internal documents: upload, list, and questions answered with citations.
import type { FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, downloadFile, fetchBlob, type DocumentFile } from "../../api/client";
import { Badge, Button, Card, ErrorBox, Field, Input, Table, fmtDate } from "../../components/ui";
import AskPanel from "./AskPanel";

/** A PDF opens at the page; other formats are downloaded. The tab opens first, or browsers block it as a pop-up. */
export async function openDocument(projectId: string, id: string, name: string, page = 1) {
  const path = `/api/projects/${projectId}/documents/${id}/file`;
  if (!name.toLowerCase().endsWith(".pdf")) return downloadFile(path, name);
  const tab = window.open("", "_blank");
  try {
    const url = URL.createObjectURL(await fetchBlob(path));
    if (tab) tab.location.href = `${url}#page=${page}`;
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) { tab?.close(); throw e; }
}

export default function DocumentsTab({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const key = ["documents", projectId], base = `/api/projects/${projectId}/documents`;
  const docs = useQuery({ queryKey: key, queryFn: () => api.get<DocumentFile[]>(base),
    refetchInterval: (q) => (q.state.data?.some((d) => ["pending", "reading"].includes(d.status)) ? 1500 : false) });
  const refresh = () => qc.invalidateQueries({ queryKey: key });
  const upload = useMutation({ mutationFn: (f: FormData) => api.post<DocumentFile>(base, f), onSuccess: refresh });
  const remove = useMutation({ mutationFn: (id: string) => api.del(`${base}/${id}`), onSuccess: refresh });
  const open = useMutation({ mutationFn: (d: DocumentFile) => openDocument(projectId, d.id, d.name) });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, data = new FormData(form);
    if (!data.get("keep_days")) data.delete("keep_days");
    upload.mutate(data, { onSuccess: () => form.reset() });
  }
  return (
    <div className="space-y-6">
      <AskPanel projectId={projectId} />
      <Card title={t("docs.title")}>
        <form onSubmit={submit} className="mb-5 space-y-3">
          <p className="text-sm text-muted-foreground">{t("docs.hint")}</p>
          <div className="grid items-end gap-3 sm:grid-cols-[2fr_1fr_auto]">
            <Field label={t("collection.file")}><Input type="file" name="file" required accept=".pdf,.docx,.pptx,.xlsx,.csv,.txt,.md,.html,.htm" /></Field>
            <Field label={t("docs.keep")}><Input type="number" name="keep_days" min={1} max={3650} /></Field>
            <Button type="submit" disabled={upload.isPending}>{t("docs.upload")}</Button>
          </div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" name="redact" value="true" className="size-4 accent-primary" />{t("docs.redact")}</label>
        </form>
        <ErrorBox error={docs.error ?? upload.error ?? remove.error ?? open.error} />
        {docs.data?.length ? (
          <Table head={[t("common.name"), t("common.status"), t("docs.size"), t("docs.personal"), ""]}>
            {docs.data.map((d) => (
              <tr key={d.id} className="align-top">
                <td className="px-3 py-2"><bdi className="font-medium">{d.name}</bdi><span className="block text-xs text-muted-foreground">{fmtDate(d.created_at)}{d.expires_at && ` · ${t("docs.expires", { date: fmtDate(d.expires_at) })}`}</span></td>
                <td className="px-3 py-2"><Badge value={d.status} />{[d.error, ...d.warnings].filter(Boolean).map((w) => <span key={w} className="mt-1 block max-w-sm text-xs text-muted-foreground">{w}</span>)}</td>
                <td className="px-3 py-2 tabular-nums">{d.unit ? d.pages : "—"}</td>
                <td className="px-3 py-2 text-xs">{Object.entries(d.personal_data).map(([k, n]) => `${n} ${t(`personalKind.${k}`)}`).join(", ") || "—"}{d.redact && Object.keys(d.personal_data).length > 0 && ` (${t("docs.hidden")})`}</td>
                <td className="whitespace-nowrap px-3 py-2 text-end">
                  <Button variant="ghost" aria-label={`${t("docs.open")}: ${d.name}`} onClick={() => open.mutate(d)}>{t("docs.open")}</Button>
                  <Button variant="ghost" aria-label={`${t("common.remove")}: ${d.name}`} onClick={() => remove.mutate(d.id)}>{t("common.remove")}</Button>
                </td>
              </tr>
            ))}
          </Table>
        ) : <p className="text-sm text-muted-foreground">{t("docs.none")}</p>}
      </Card>
    </div>
  );
}
