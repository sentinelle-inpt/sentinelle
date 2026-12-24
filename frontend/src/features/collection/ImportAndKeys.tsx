import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type Credential, type Source } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input, Table } from "../../components/ui";

export function ImportCard({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const send = useMutation({
    mutationFn: (form: FormData) => api.post<Source>(`/api/projects/${projectId}/imports`, form),
    onSuccess: () => Promise.all(["sources", "overview"].map((k) => qc.invalidateQueries({ queryKey: [k, projectId] }))),
  });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    send.mutate(new FormData(form), { onSuccess: () => form.reset() });
  }
  return (
    <Card title={t("collection.import")}>
      <form className="space-y-4" onSubmit={submit}>
        <p className="text-sm text-muted-foreground">{t("collection.importHint")}</p>
        <Field label={t("collection.file")}><Input type="file" name="file" accept=".csv,.xlsx" required /></Field>
        <Field label={t("common.competitor")}><Input name="competitor" maxLength={120} /></Field>
        <ErrorBox error={send.error} />
        {send.data && <p role="status" className="text-sm">{t("collection.imported", { name: send.data.name })}</p>}
        <Button type="submit" disabled={send.isPending}>{t("collection.send")}</Button>
      </form>
    </Card>
  );
}

const EMPTY = { name: "", host: "", secret: "" };

export function KeysCard() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["credentials"] });
  const keys = useQuery({ queryKey: ["credentials"], queryFn: () => api.get<Credential[]>("/api/credentials") });
  const [form, setForm] = useState(EMPTY);
  const add = useMutation({ mutationFn: () => api.post<Credential>("/api/credentials", form), onSuccess: () => { setForm(EMPTY); return refresh(); } });
  const remove = useMutation({ mutationFn: (id: string) => api.del(`/api/credentials/${id}`), onSuccess: refresh });
  const input = (k: keyof typeof EMPTY) => ({ value: form[k], required: true, onChange: (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value }) });
  return (
    <Card title={t("collection.keys")}>
      <p className="mb-4 text-sm text-muted-foreground">{t("collection.keysHint", { example: "${credential.name}" })}</p>
      {keys.data?.length ? (
        <Table head={[t("common.name"), t("collection.host"), ""]}>
          {keys.data.map((k) => <tr key={k.id}><td className="px-3 py-2 font-medium">{k.name}</td><td className="px-3 py-2">{k.host}</td><td className="px-3 py-2 text-end"><Button variant="ghost" aria-label={`${t("common.remove")}: ${k.name}`} onClick={() => remove.mutate(k.id)}>{t("common.remove")}</Button></td></tr>)}
        </Table>
      ) : <p className="text-sm text-muted-foreground">{t("collection.noKeys")}</p>}
      <form className="mt-4 grid items-end gap-3 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <Field label={t("common.name")}><Input pattern="[A-Za-z][A-Za-z0-9_\-]*" maxLength={40} {...input("name")} /></Field>
        <Field label={t("collection.host")}><Input placeholder="www.googleapis.com" {...input("host")} /></Field>
        <Field label={t("collection.secret")}><Input type="password" autoComplete="off" minLength={4} {...input("secret")} /></Field>
        <Button type="submit" disabled={add.isPending}>{t("collection.addKey")}</Button>
      </form>
      <ErrorBox error={keys.error ?? add.error ?? remove.error} />
    </Card>
  );
}
