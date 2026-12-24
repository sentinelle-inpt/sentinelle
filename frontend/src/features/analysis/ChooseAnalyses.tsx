import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type Config, type ConfigSettings } from "../../api/client";
import { Card, ErrorBox } from "../../components/ui";
import { MODULES } from "../plan/items";

export default function ChooseAnalyses({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const path = `/api/projects/${projectId}/config`;
  const config = useQuery({ queryKey: ["config", projectId], queryFn: () => api.get<Config>(path) });
  const save = useMutation({ mutationFn: (s: ConfigSettings) => api.put<Config>(path, s),
    onSuccess: (c) => { qc.setQueryData(["config", projectId], c); void qc.invalidateQueries({ queryKey: ["overview", projectId] }); } });
  const s = config.data?.settings, on = (s?.analysis?.modules ?? []) as string[];
  if (!s) return <ErrorBox error={config.error} />;
  const toggle = (m: string, add: boolean) => save.mutate({ ...s, analysis: { ...s.analysis, modules: (add ? [...on, m] : on.filter((x) => x !== m)) as never } } as ConfigSettings);
  return (
    <Card title={t("analysis.choose")} actions={<span className="text-sm text-muted-foreground">{t("analysis.chooseHint")}</span>}>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {MODULES.map((m) => (
          <label key={m} className="flex gap-2 text-sm">
            <input type="checkbox" aria-label={t(`module.${m}`)} className="mt-0.5 size-4 shrink-0 accent-primary" checked={on.includes(m)} disabled={m === "competitor_comparison" || save.isPending} onChange={(e) => toggle(m, e.target.checked)} />
            <span><span className="font-medium">{t(`module.${m}`)}</span><span className="block text-xs text-muted-foreground">{t(`moduleHint.${m}`)}</span></span>
          </label>
        ))}
      </div>
      <ErrorBox error={save.error} />
    </Card>
  );
}
