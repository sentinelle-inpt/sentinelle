// Alerts of a project, the rules behind them, and where messages go.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type Alert, type AlertRule, type AlertRuleIn, type Channel, type Vocabulary } from "../../api/client";
import { Badge, Button, Card, ErrorBox, Field, Input, Select, Tag, fmtDate } from "../../components/ui";

const KINDS = ["price_change", "threshold", "new_item", "out_of_stock", "news_spike", "bad_tone"] as const;
const CHANNELS = ["email", "slack", "teams", "webhook"] as const;

function Rules({ projectId, channels }: { projectId: string; channels: Channel[] }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const path = `/api/projects/${projectId}/alert-rules`, refresh = () => qc.invalidateQueries({ queryKey: ["alert-rules", projectId] });
  const [kind, setKind] = useState<(typeof KINDS)[number]>("price_change");
  const rules = useQuery({ queryKey: ["alert-rules", projectId], queryFn: () => api.get<AlertRule[]>(path) });
  const vocabulary = useQuery({ queryKey: ["vocabulary", projectId], queryFn: () => api.get<Vocabulary>(`/api/projects/${projectId}/vocabulary`) });
  const add = useMutation({ mutationFn: (r: AlertRuleIn) => api.post<AlertRule>(path, r), onSuccess: refresh });
  const remove = useMutation({ mutationFn: (id: string) => api.del(`${path}/${id}`), onSuccess: refresh });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, f = new FormData(form), num = (k: string) => (f.get(k) ? Number(f.get(k)) : null);
    const spec = { kind, ...(kind === "price_change" && { direction: f.get("direction"), percent: num("percent") }), ...(kind === "threshold" && { op: f.get("op"), value: num("value") }),
      competitors: f.get("competitor") ? [f.get("competitor")] : [] };
    add.mutate({ name: String(f.get("name")), spec, channel_ids: f.getAll("channel").map(String), enabled: true, quiet_from: num("quiet_from"), quiet_to: num("quiet_to") } as AlertRuleIn, { onSuccess: () => form.reset() });
  }
  const says = (r: AlertRule) => [t(`alertKind.${r.spec.kind}`), r.spec.kind === "price_change" && `${t(`direction.${r.spec.direction ?? "any"}`)} ≥ ${r.spec.percent}%`,
    r.spec.kind === "threshold" && `${t(`direction.${r.spec.op ?? "below"}`)} ${r.spec.value}`, r.spec.competitors?.join(", ")].filter(Boolean).join(" · ");
  return (
    <Card title={t("alerts.rules")} actions={<span className="text-sm text-muted-foreground">{t("alerts.rulesHint")}</span>}>
      <ul className="mb-4 divide-y">
        {rules.data?.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
            <span><span className="font-medium"><bdi>{r.name}</bdi></span> <span className="text-muted-foreground">{says(r)} → {channels.filter((c) => r.channel_ids?.includes(c.id)).map((c) => c.name).join(", ") || t("alerts.noChannel")}</span></span>
            <Button variant="ghost" aria-label={`${t("common.remove")}: ${r.name}`} onClick={() => remove.mutate(r.id)}>{t("common.remove")}</Button>
          </li>
        ))}
      </ul>
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Field label={t("common.name")}><Input name="name" required maxLength={160} /></Field>
        <Field label={t("alerts.kind")}><Select value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>{KINDS.map((k) => <option key={k} value={k}>{t(`alertKind.${k}`)}</option>)}</Select></Field>
        {kind === "price_change" && <>
          <Field label={t("alerts.direction")}><Select name="direction">{(["down", "up", "any"] as const).map((d) => <option key={d} value={d}>{t(`direction.${d}`)}</option>)}</Select></Field>
          <Field label={t("alerts.percent")}><Input type="number" name="percent" min={0.1} step="any" defaultValue={5} required /></Field></>}
        {kind === "threshold" && <>
          <Field label={t("alerts.direction")}><Select name="op">{(["below", "above"] as const).map((d) => <option key={d} value={d}>{t(`direction.${d}`)}</option>)}</Select></Field>
          <Field label={t("alerts.value")}><Input type="number" name="value" step="any" required /></Field></>}
        <Field label={t("alerts.competitor")}><Select name="competitor"><option value="">{t("dash.all")}</option>{vocabulary.data?.values.competitor?.map((c) => <option key={c}>{c}</option>)}</Select></Field>
        <Field label={t("alerts.quiet")}><Input type="number" name="quiet_from" min={0} max={23} /></Field>
        <Field label={t("alerts.quietTo")}><Input type="number" name="quiet_to" min={0} max={23} /></Field>
        <Button type="submit" disabled={add.isPending}>{t("alerts.add")}</Button>
        {channels.length > 0 && (
          <fieldset className="flex flex-wrap gap-4 text-sm sm:col-span-2 lg:col-span-4"><legend className="mb-1.5 font-medium">{t("alerts.sendTo")}</legend>
            {channels.map((c) => <label key={c.id} className="flex items-center gap-2"><input type="checkbox" name="channel" value={c.id} className="size-4 accent-primary" /><bdi>{c.name}</bdi></label>)}
          </fieldset>
        )}
      </form>
      <ErrorBox error={rules.error ?? add.error ?? remove.error} />
    </Card>
  );
}

function Channels({ channels }: { channels: Channel[] }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["channels"] });
  const [kind, setKind] = useState<(typeof CHANNELS)[number]>("email");
  const add = useMutation({ mutationFn: (b: object) => api.post<Channel>("/api/channels", b), onSuccess: refresh });
  const remove = useMutation({ mutationFn: (id: string) => api.del(`/api/channels/${id}`), onSuccess: refresh });
  const test = useMutation({ mutationFn: (id: string) => api.post(`/api/channels/${id}/test`) });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, f = new FormData(form);
    add.mutate({ name: f.get("name"), kind, target: f.get("target"), secret: f.get("secret") || null }, { onSuccess: () => form.reset() });
  }
  return (
    <Card title={t("alerts.channels")}>
      <p className="mb-3 text-sm text-muted-foreground">{t("alerts.channelsHint")}</p>
      <ul className="mb-4 divide-y">
        {channels.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
            <span><span className="font-medium"><bdi>{c.name}</bdi></span> <Tag>{t(`channelKind.${c.kind}`)}</Tag> <bdi className="text-muted-foreground">{c.hint}</bdi></span>
            <span><Button variant="ghost" aria-label={`${t("alerts.test")}: ${c.name}`} disabled={test.isPending} onClick={() => test.mutate(c.id)}>{t("alerts.test")}</Button>
              <Button variant="ghost" aria-label={`${t("common.remove")}: ${c.name}`} onClick={() => remove.mutate(c.id)}>{t("common.remove")}</Button></span>
          </li>
        ))}
      </ul>
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Field label={t("common.name")}><Input name="name" required maxLength={80} /></Field>
        <Field label={t("common.type")}><Select value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>{CHANNELS.map((k) => <option key={k} value={k}>{t(`channelKind.${k}`)}</option>)}</Select></Field>
        <Field label={t("alerts.target")}><Input name="target" type={kind === "email" ? "email" : "url"} required autoComplete="off" /></Field>
        {kind === "webhook" && <Field label={t("alerts.secret")}><Input name="secret" type="password" minLength={16} required autoComplete="new-password" /></Field>}
        <Button type="submit" disabled={add.isPending}>{t("alerts.add")}</Button>
      </form>
      <div aria-live="polite">{test.isSuccess && <p className="mt-2 text-sm text-success">{t("alerts.tested")}</p>}</div>
      <ErrorBox error={add.error ?? remove.error ?? test.error} />
    </Card>
  );
}

export default function AlertsTab({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const path = `/api/projects/${projectId}/alerts`;
  const alerts = useQuery({ queryKey: ["alerts", projectId], queryFn: () => api.get<Alert[]>(path) });
  const channels = useQuery({ queryKey: ["channels"], queryFn: () => api.get<Channel[]>("/api/channels") });
  const read = useMutation({ mutationFn: () => api.post(`${path}/read`), onSuccess: () => { void qc.invalidateQueries({ queryKey: ["alerts", projectId] }); void qc.invalidateQueries({ queryKey: ["unread", projectId] }); } });
  const name = (id?: string | null) => channels.data?.find((c) => c.id === id)?.name ?? "—";
  return (
    <div className="space-y-6">
      <Card title={t("alerts.title")} actions={alerts.data?.some((a) => !a.read_at) && <Button variant="secondary" onClick={() => read.mutate()}>{t("alerts.read")}</Button>}>
        <ErrorBox error={alerts.error ?? channels.error ?? read.error} />
        {alerts.data?.length === 0 && <p className="text-sm text-muted-foreground">{t("alerts.none")}</p>}
        <ul className="space-y-3">
          {alerts.data?.map((a) => (
            <li key={a.id} className={`border-s-2 ps-3 text-sm ${a.read_at ? "border-border" : "border-danger"}`}>
              <p><span className="font-medium"><bdi>{a.title}</bdi></span> <span className="text-xs text-muted-foreground">{fmtDate(a.created_at)}</span></p>
              <ul className="list-disc ps-5">{a.hits.slice(0, 10).map((h) => <li key={h.text}><bdi>{h.text}</bdi>{/^https?:/.test(h.source_url ?? "") && <a href={h.source_url} target="_blank" rel="noreferrer" className="ms-2 text-primary underline">{t("common.source")}</a>}</li>)}</ul>
              {a.deliveries.map((d, i) => <p key={i} className="mt-1 text-xs text-muted-foreground"><bdi>{name(d.channel_id)}</bdi> <Badge value={d.status} /> {d.error}</p>)}
            </li>
          ))}
        </ul>
      </Card>
      <Rules projectId={projectId} channels={channels.data ?? []} />
      <Channels channels={channels.data ?? []} />
    </div>
  );
}
