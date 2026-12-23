// Overview: status, recent activity, key indicators (owner: M2).
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import type { Overview } from "../../api/client";
import { Badge, Card, Stat, fmtDate } from "../../components/ui";

export default function OverviewTab({ overview, projectId }: { overview?: Overview; projectId: string }) {
  const { t } = useTranslation();
  if (!overview) return null;
  const last = overview.latest_execution;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-4">
        <Stat label={t("overview.sources")} value={overview.sources} />
        <Stat label={t("overview.executions")} value={overview.executions} />
        <Stat label={t("overview.configuration")} value={overview.config_version ? `v${overview.config_version}` : "—"} sub={t("overview.versioned")} />
        <Stat label={t("overview.latest")} value={last ? <Badge value={last.status} /> : "—"} sub={last ? fmtDate(last.created_at) : t("overview.neverRun")} />
      </div>
      <Card title={t("overview.about")}>
        <p className="text-sm text-foreground">{overview.project.description || t("projects.noDescription")}</p>
        {overview.project.industry && <p className="mt-2 text-sm text-muted-foreground">{t("overview.market", { name: overview.project.industry })}</p>}
        <div className="mt-4 flex gap-3 text-sm">
          <Link className="text-primary hover:underline" to={`/projects/${projectId}/executions`}>{t("overview.toRuns")}</Link>
          {last && <Link className="text-primary hover:underline" to={`/projects/${projectId}/analysis`}>{t("overview.toAnalysis")}</Link>}
        </div>
      </Card>
    </div>
  );
}
