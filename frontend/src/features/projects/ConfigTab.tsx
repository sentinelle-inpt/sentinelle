// Configuration & Sources: versioned settings and registered sources (owner: M2).
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Config, type Source } from "../../api/client";
import AgentLog from "../agents/AgentLog";
import { Badge, Button, Card, ErrorBox, Field, Table, Tag, Textarea, fmtDate } from "../../components/ui";

export default function ConfigTab({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const configs = useQuery({ queryKey: ["configs", projectId], queryFn: () => api.get<Config[]>(`/api/projects/${projectId}/configs`) });
  const sources = useQuery({ queryKey: ["sources", projectId], queryFn: () => api.get<Source[]>(`/api/projects/${projectId}/sources`) });
  const latest = configs.data?.[0];
  const [objective, setObjective] = useState("");
  // Another version was loaded: show its objective.
  const [shown, setShown] = useState<string>();
  if (latest && latest.id !== shown) { setShown(latest.id); setObjective(latest.settings.objective ?? ""); }

  const settings = latest?.settings;
  const [editing, setEditing] = useState<{ source: Source; text: string }>();
  const [badJson, setBadJson] = useState(false);

  const saveConfig = useMutation({
    mutationFn: () => api.put<Config>(`/api/projects/${projectId}/config`, { ...latest?.settings, objective }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["configs", projectId] }); qc.invalidateQueries({ queryKey: ["overview", projectId] }); },
  });
  const removeSource = useMutation({
    mutationFn: (id: string) => api.del(`/api/projects/${projectId}/sources/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sources", projectId] }),
  });

  const saveRules = useMutation({
    mutationFn: ({ source, schema }: { source: Source; schema: Record<string, unknown> | null }) =>
      api.patch<Source>(`/api/projects/${projectId}/sources/${source.id}`, { ...source, extraction_schema: schema }),
    onSuccess: () => { setEditing(undefined); return qc.invalidateQueries({ queryKey: ["sources", projectId] }); },
  });
  function submitRules() {
    if (!editing) return;
    try {
      const schema: unknown = editing.text.trim() ? JSON.parse(editing.text) : null;
      if (schema !== null && (typeof schema !== "object" || Array.isArray(schema))) throw new Error("not an object");
      setBadJson(false);
      saveRules.mutate({ source: editing.source, schema: schema as Record<string, unknown> | null });
    } catch { setBadJson(true); }
  }
  const needsRules = (s: Source) => s.source_type.endsWith("_page") && !s.extraction_schema?.baseSelector;

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card title={t("config.current")} className="lg:col-span-2">
        <div className="space-y-4">
          <Field label={t("config.objective")} hint={t("config.objectiveHint")}>
            <Textarea className="font-sans" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} />
          </Field>
          {settings && (
            <dl className="grid grid-cols-3 gap-2 text-sm">
              <dt className="text-muted-foreground">{t("config.analyses")}</dt><dd className="col-span-2">{settings.analysis?.modules?.map((m) => t(`module.${m}`)).join(", ")}</dd>
              <dt className="text-muted-foreground">{t("config.keywords")}</dt><dd className="col-span-2">{settings.collection?.keywords?.join(", ") || "—"}</dd>
              <dt className="text-muted-foreground">{t("config.scope")}</dt><dd className="col-span-2">{[settings.collection?.geography, settings.collection?.language, ...(settings.collection?.countries ?? []), ...(settings.collection?.languages ?? []), settings.analysis?.currency].filter(Boolean).join(" · ") || "—"}</dd>
              {!!settings.competitors?.length && <><dt className="text-muted-foreground">{t("planKind.competitor")}</dt><dd className="col-span-2">{settings.competitors.map((c) => c.name).join(", ")}</dd></>}
              {!!settings.news_queries?.length && <><dt className="text-muted-foreground">{t("planKind.news_query")}</dt><dd className="col-span-2">{settings.news_queries.map((n) => n.query).join(", ")}</dd></>}
              {settings.schedule && <><dt className="text-muted-foreground">{t("planKind.schedule")}</dt><dd className="col-span-2">{t(`frequency.${settings.schedule.frequency}`)}<span className="block text-xs text-muted-foreground">{t("plan.scheduleLater")}</span></dd></>}
            </dl>
          )}
          <ErrorBox error={saveConfig.error} />
          <Button onClick={() => saveConfig.mutate()} disabled={saveConfig.isPending || objective === latest?.settings.objective}>{t("config.save")}</Button>
        </div>
      </Card>
      <Card title={t("config.history")}>
        <ul className="space-y-2 text-sm">
          {configs.data?.map((c) => (
            <li key={c.id} className="flex justify-between"><span className="font-medium">v{c.version}</span><span className="text-muted-foreground">{fmtDate(c.created_at)}</span></li>
          ))}
        </ul>
      </Card>
      <Card title={t("config.sources")} className="lg:col-span-3">
        <ErrorBox error={removeSource.error} />
        <Table head={[t("common.name"), t("common.competitor"), t("common.type"), t("wizard.url"), t("common.status"), ""]}>
          {sources.data?.map((s) => (
            <tr key={s.id}>
              <td className="px-3 py-2 font-medium">{s.name}</td>
              <td className="px-3 py-2">{s.competitor ?? "—"}</td>
              <td className="px-3 py-2">{t(`sourceType.${s.source_type}`)}</td>
              <td className="max-w-xs truncate px-3 py-2 text-muted-foreground" title={s.url}>{s.url}</td>
              <td className="px-3 py-2">{needsRules(s) ? <Tag tone="warning">{t("config.needsRules")}</Tag> : <Badge value={s.status} />}</td>
              <td className="whitespace-nowrap px-3 py-2 text-end">{s.source_type.endsWith("_page") && <Button variant="ghost" aria-label={`${t("config.rules")}: ${s.name}`} onClick={() => { setBadJson(false); saveRules.reset(); setEditing({ source: s, text: s.extraction_schema ? JSON.stringify(s.extraction_schema, null, 2) : "" }); }}>{t("config.rules")}</Button>}<Button variant="ghost" onClick={() => removeSource.mutate(s.id)}>{t("common.remove")}</Button></td>
            </tr>
          ))}
        </Table>
        {sources.data?.some(needsRules) && <p className="mt-3 text-sm text-muted-foreground">{t("config.needsRulesHint")}</p>}
        {editing && (
          <div className="mt-4 space-y-3 rounded-lg bg-muted/50 p-4">
            <Field label={`${t("wizard.schema")}: ${editing.source.name}`} hint={t("wizard.schemaHint")}>
              <Textarea dir="ltr" rows={10} value={editing.text} onChange={(e) => setEditing({ ...editing, text: e.target.value })} />
            </Field>
            <ErrorBox error={badJson ? { message: t("wizard.badJson") } : saveRules.error} />
            <div className="flex gap-2"><Button disabled={saveRules.isPending} onClick={submitRules}>{t("config.saveRules")}</Button>
              <Button variant="ghost" onClick={() => setEditing(undefined)}>{t("common.cancel")}</Button></div>
          </div>
        )}
      </Card>
      <AgentLog projectId={projectId} className="lg:col-span-3" />
    </div>
  );
}
