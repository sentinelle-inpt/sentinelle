// Configuration & Sources: versioned settings and registered sources (owner: M2).
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Config, type Source } from "../../api/client";
import { Badge, Button, Card, ErrorBox, Field, Table, Textarea, fmtDate } from "../../components/ui";

export default function ConfigTab({ projectId }: { projectId: string }) {
  const qc = useQueryClient();
  const configs = useQuery({ queryKey: ["configs", projectId], queryFn: () => api.get<Config[]>(`/api/projects/${projectId}/configs`) });
  const sources = useQuery({ queryKey: ["sources", projectId], queryFn: () => api.get<Source[]>(`/api/projects/${projectId}/sources`) });
  const latest = configs.data?.[0];
  const [objective, setObjective] = useState("");
  useEffect(() => setObjective(latest?.settings.objective ?? ""), [latest?.id]);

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
      <Card title="Current configuration" className="lg:col-span-2">
        <div className="space-y-4">
          <Field label="Objective" hint="Saving creates a new configuration version; earlier executions keep theirs.">
            <Textarea className="font-sans" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} />
          </Field>
          {latest && (
            <dl className="grid grid-cols-3 gap-2 text-sm">
              <dt className="text-slate-500">Analyses</dt><dd className="col-span-2">{latest.settings.analysis?.modules?.join(", ")}</dd>
              <dt className="text-slate-500">Keywords</dt><dd className="col-span-2">{latest.settings.collection?.keywords?.join(", ") || "—"}</dd>
              <dt className="text-slate-500">Scope</dt><dd className="col-span-2">{[latest.settings.collection?.geography, latest.settings.collection?.language].filter(Boolean).join(" · ") || "—"}</dd>
            </dl>
          )}
          <ErrorBox error={saveConfig.error} />
          <Button onClick={() => saveConfig.mutate()} disabled={saveConfig.isPending || objective === latest?.settings.objective}>Save as new version</Button>
        </div>
      </Card>
      <Card title="Version history">
        <ul className="space-y-2 text-sm">
          {configs.data?.map((c) => (
            <li key={c.id} className="flex justify-between"><span className="font-medium">v{c.version}</span><span className="text-slate-500">{fmtDate(c.created_at)}</span></li>
          ))}
        </ul>
      </Card>
      <Card title="Sources" className="lg:col-span-3">
        <ErrorBox error={removeSource.error} />
        <Table head={["Name", "Competitor", "Type", "URL", "Status", ""]}>
          {sources.data?.map((s) => (
            <tr key={s.id}>
              <td className="px-3 py-2 font-medium">{s.name}</td>
              <td className="px-3 py-2">{s.competitor ?? "—"}</td>
              <td className="px-3 py-2">{s.source_type.replace(/_/g, " ")}</td>
              <td className="max-w-xs truncate px-3 py-2 text-slate-500" title={s.url}>{s.url}</td>
              <td className="px-3 py-2"><Badge value={s.status} /></td>
              <td className="px-3 py-2 text-right"><Button variant="ghost" onClick={() => removeSource.mutate(s.id)}>Remove</Button></td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
