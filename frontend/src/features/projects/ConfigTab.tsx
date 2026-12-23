// Configuration & Sources: versioned settings and registered sources (owner: M2).
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Config, type Source } from "../../api/client";
import { Badge, Button, Card, ErrorBox, Field, Table, Textarea, fmtDate } from "../../components/ui";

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

  const saveConfig = useMutation({
    mutationFn: () => api.put<Config>(`/api/projects/${projectId}/config`, { ...latest?.settings, objective }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["configs", projectId] }); qc.invalidateQueries({ queryKey: ["overview", projectId] }); },
  });
  const removeSource = useMutation({
    mutationFn: (id: string) => api.del(`/api/projects/${projectId}/sources/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sources", projectId] }),
  });

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card title={t("config.current")} className="lg:col-span-2">
        <div className="space-y-4">
          <Field label={t("config.objective")} hint={t("config.objectiveHint")}>
            <Textarea className="font-sans" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} />
          </Field>
          {latest && (
            <dl className="grid grid-cols-3 gap-2 text-sm">
              <dt className="text-muted-foreground">{t("config.analyses")}</dt><dd className="col-span-2">{latest.settings.analysis?.modules?.map((m) => t(`module.${m}`)).join(", ")}</dd>
              <dt className="text-muted-foreground">{t("config.keywords")}</dt><dd className="col-span-2">{latest.settings.collection?.keywords?.join(", ") || "—"}</dd>
              <dt className="text-muted-foreground">{t("config.scope")}</dt><dd className="col-span-2">{[latest.settings.collection?.geography, latest.settings.collection?.language].filter(Boolean).join(" · ") || "—"}</dd>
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
              <td className="px-3 py-2"><Badge value={s.status} /></td>
              <td className="px-3 py-2 text-end"><Button variant="ghost" onClick={() => removeSource.mutate(s.id)}>{t("common.remove")}</Button></td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
