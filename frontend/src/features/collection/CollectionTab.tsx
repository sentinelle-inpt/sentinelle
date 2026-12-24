// How data arrives: schedule, proposed sources, source health, imports and stored keys.
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type PageChange, type Source } from "../../api/client";
import { Badge, Card, ErrorBox, Table, fmtDate, fmtPercent } from "../../components/ui";
import HealthCard from "./HealthCard";
import { ImportCard, KeysCard } from "./ImportAndKeys";
import ProposalsCard from "./ProposalsCard";
import ScheduleCard from "./ScheduleCard";

function ChangesCard({ projectId, sources }: { projectId: string; sources: Source[] }) {
  const { t } = useTranslation();
  const changes = useQuery({ queryKey: ["changes", projectId], queryFn: () => api.get<PageChange[]>(`/api/projects/${projectId}/changes`) });
  const name = (id: string) => sources.find((s) => s.id === id)?.name ?? "—";
  return (
    <Card title={t("collection.changes")}>
      <ErrorBox error={changes.error} />
      {changes.data?.length ? (
        <Table head={[t("collection.when"), t("common.source"), t("common.type"), t("runs.notes"), t("collection.looks")]}>
          {changes.data.map((c) => (
            <tr key={c.id}>
              <td className="whitespace-nowrap px-3 py-2">{fmtDate(c.created_at)}</td>
              <td className="px-3 py-2 font-medium">{name(c.source_id)}</td>
              <td className="px-3 py-2"><Badge value={c.kind} /></td>
              <td className="px-3 py-2">{c.detail}</td>
              <td className="px-3 py-2 text-muted-foreground">{c.visual_change == null ? "—" : t("collection.differs", { share: fmtPercent(c.visual_change * 100) })}</td>
            </tr>
          ))}
        </Table>
      ) : <p className="text-sm text-muted-foreground">{t("collection.noChanges")}</p>}
    </Card>
  );
}

export default function CollectionTab({ projectId }: { projectId: string }) {
  const sources = useQuery({ queryKey: ["sources", projectId], queryFn: () => api.get<Source[]>(`/api/projects/${projectId}/sources`) });
  const list = sources.data ?? [];
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <ScheduleCard projectId={projectId} />
      <ImportCard projectId={projectId} />
      <div className="min-w-0 space-y-6 lg:col-span-2">
        <ErrorBox error={sources.error} />
        <ProposalsCard projectId={projectId} />
        <HealthCard projectId={projectId} sources={list} />
        <ChangesCard projectId={projectId} sources={list} />
        <KeysCard />
      </div>
    </div>
  );
}
