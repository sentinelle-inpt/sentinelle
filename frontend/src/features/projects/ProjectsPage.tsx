// Workspace dashboard: the user's projects (owner: M2).
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api, type Project } from "../../api/client";
import { Badge, buttonStyles, Empty, ErrorBox, Skeleton, fmtDate } from "../../components/ui";

export default function ProjectsPage() {
  const { t } = useTranslation();
  const { data, error, isLoading } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">{t("nav.projects")}</h1>
          <p className="text-sm text-muted-foreground">{t("projects.subtitle")}</p>
        </div>
        <Link to="/projects/new" className={buttonStyles()}>{t("projects.new")}</Link>
      </div>
      <ErrorBox error={error} />
      {isLoading && <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Skeleton className="h-36" /><Skeleton className="h-36" /><Skeleton className="h-36" /></div>}
      {data?.length === 0 && <Empty>{t("projects.empty")}</Empty>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((p) => (
          <Link key={p.id} to={`/projects/${p.id}`} className="rounded-xl border border-border bg-card p-5 shadow-sm transition hover:border-primary/50 hover:shadow">
            <div className="flex items-start justify-between gap-2">
              <h2 className="font-semibold text-foreground">{p.name}</h2>
              <Badge value={p.status} />
            </div>
            <p className="mt-2 line-clamp-2 text-sm text-muted-foreground">{p.description || t("projects.noDescription")}</p>
            <p className="mt-3 text-xs text-muted-foreground">{t("projects.updated", { date: fmtDate(p.updated_at) })}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
