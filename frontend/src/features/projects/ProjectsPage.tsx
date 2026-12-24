// The user's projects (owner: M2): cards or list, with search and a status filter.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LayoutGrid, List, Plus } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api, type Project } from "../../api/client";
import { Badge, Button, buttonStyles, Empty, ErrorBox, Input, Select, Skeleton, Table, fmtDate } from "../../components/ui";

const MODES = [["grid", LayoutGrid], ["list", List]] as const;
type Mode = (typeof MODES)[number][0];
const STATUSES = ["active", "draft", "archived"] as const;

export default function ProjectsPage() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [mode, setMode] = useState<Mode>("grid");
  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/api/projects/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects"] }),
  });
  const words = search.trim().toLowerCase();
  const matches = (data ?? []).filter((p) => (!status || p.status === status)
    && `${p.name} ${p.industry} ${p.description}`.toLowerCase().includes(words));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold">{t("nav.projects")}</h1>
        <Link to="/projects/new" className={buttonStyles()}><Plus />{t("projects.new")}</Link>
      </div>
      <ErrorBox error={error ?? remove.error} />
      {!!data?.length && (
        <div className="flex flex-wrap items-center gap-3">
          <Input type="search" className="w-full sm:w-72" aria-label={t("archive.search")} placeholder={t("archive.search")} value={search} onChange={(e) => setSearch(e.target.value)} />
          <Select className="w-auto" aria-label={t("common.status")} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">{t("archive.allStatuses")}</option>
            {STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
          </Select>
          <div className="ms-auto flex gap-1">
            {MODES.map(([m, Icon]) => (
              <Button key={m} variant="ghost" size="icon" title={t(`archive.${m}`)} aria-label={t(`archive.${m}`)} aria-pressed={m === mode}
                className="aria-pressed:bg-accent aria-pressed:text-accent-foreground" onClick={() => setMode(m)}><Icon aria-hidden /></Button>
            ))}
          </div>
        </div>
      )}
      {isLoading ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Skeleton className="h-36" /><Skeleton className="h-36" /><Skeleton className="h-36" /></div>
        : !data ? null
        : !data.length ? <Empty>{t("projects.empty")}</Empty>
        : !matches.length ? (
          <Empty>
            <p className="mb-3">{t("archive.noMatch")}</p>
            <Button variant="secondary" onClick={() => { setSearch(""); setStatus(""); }}>{t("archive.clear")}</Button>
          </Empty>
        ) : mode === "grid" ? (
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {matches.map((p) => (
              <li key={p.id}>
                <Link to={`/projects/${p.id}`} className="flex h-full flex-col rounded-xl border bg-card p-5 shadow-xs transition-colors hover:border-primary">
                  <div className="flex items-start justify-between gap-3">
                    <h2 dir="auto" className="min-w-0 break-words font-semibold">{p.name}</h2>
                    <Badge value={p.status} />
                  </div>
                  <p dir="auto" className="mb-4 mt-2 line-clamp-2 text-sm text-muted-foreground">{p.description || t("projects.noDescription")}</p>
                  <p className="mt-auto text-xs text-muted-foreground">{p.industry && <><bdi>{p.industry}</bdi> · </>}{fmtDate(p.updated_at)}</p>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <Table head={[t("common.name"), t("projects.sector"), t("common.status"), t("projects.updated"), ""]}>
            {matches.map((p) => (
              <tr key={p.id}>
                <td className="px-3 py-2 font-medium"><Link dir="auto" className="text-primary hover:underline" to={`/projects/${p.id}`}>{p.name}</Link></td>
                <td className="px-3 py-2"><bdi>{p.industry || "—"}</bdi></td>
                <td className="px-3 py-2"><Badge value={p.status} /></td>
                <td className="whitespace-nowrap px-3 py-2">{fmtDate(p.updated_at)}</td>
                <td className="px-3 py-2 text-end">
                  <Button variant="danger" aria-label={t("archive.deleteNamed", { name: p.name })} disabled={remove.isPending}
                    onClick={() => { if (confirm(t("archive.confirmDelete", { name: p.name }))) remove.mutate(p.id); }}>{t("archive.delete")}</Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
    </div>
  );
}
