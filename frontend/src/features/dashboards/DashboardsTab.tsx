// Dashboards: view with shared filters, edit by dragging or with buttons, save as a new version.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { ArrowDown, ArrowUp, Trash2 } from "lucide-react";
import { api, type Dashboard, type DashboardDetail, type Vocabulary, type Widget } from "../../api/client";
import { Button, Empty, ErrorBox, Field, Input, Select, Skeleton } from "../../components/ui";
import { cn } from "../../lib/cn";
import AskData from "./AskData";
import WidgetCard from "./WidgetCard";
import WidgetForm from "./WidgetForm";
import { move, narrow, newId, tidy, type Filters } from "./shape";

type Spec = DashboardDetail["spec"];

export default function DashboardsTab({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const base = `/api/projects/${projectId}`;
  const [chosen, setChosen] = useState<string>();
  const [draft, setDraft] = useState<{ spec: Spec; version: number }>();
  const [dragged, setDragged] = useState<number>();
  const [filters, setFilters] = useState<Filters>({ country: "", competitor: "", days: "" });
  const vocabulary = useQuery({ queryKey: ["vocabulary", projectId], queryFn: () => api.get<Vocabulary>(`${base}/vocabulary`) });
  const list = useQuery({ queryKey: ["dashboards", projectId], queryFn: () => api.get<Dashboard[]>(`${base}/dashboards`) });
  const id = chosen ?? list.data?.[0]?.id;
  const board = useQuery({ queryKey: ["dashboard", id], enabled: !!id, queryFn: () => api.get<DashboardDetail>(`${base}/dashboards/${id}`) });
  const show = (d: DashboardDetail) => { qc.setQueryData(["dashboard", d.id], d); setChosen(d.id); setDraft(undefined); void qc.invalidateQueries({ queryKey: ["dashboards", projectId] }); };
  const create = useMutation({ mutationFn: () => api.post<DashboardDetail>(`${base}/dashboards`), onSuccess: show });
  const save = useMutation({ mutationFn: (d: { spec: Spec; version: number }) => api.put<DashboardDetail>(`${base}/dashboards/${id}`, { spec: { ...d.spec, widgets: d.spec.widgets!.map(tidy) }, base_version: d.version }), onSuccess: show });
  const remove = useMutation({ mutationFn: () => api.del(`${base}/dashboards/${id}`), onSuccess: () => { setChosen(undefined); setDraft(undefined); void qc.invalidateQueries({ queryKey: ["dashboards", projectId] }); } });

  if (!vocabulary.data || !list.data) return <><ErrorBox error={vocabulary.error ?? list.error} /><Skeleton className="h-64" /></>;
  const v = vocabulary.data, spec = draft?.spec ?? board.data?.spec, widgets = spec?.widgets ?? [];
  const setWidgets = (w: Widget[]) => setDraft((d) => d && { ...d, spec: { ...d.spec, widgets: w } });
  const start = () => board.data && setDraft({ spec: board.data.spec, version: board.data.version });
  function add(w: Widget) {
    const from = draft ?? (board.data && { spec: board.data.spec, version: board.data.version });
    if (from) setDraft({ ...from, spec: { ...from.spec, widgets: [...(from.spec.widgets ?? []), { ...w, id: newId() }] } });
  }
  const blank = (): Widget => ({ id: newId(), type: "bar", title: v.metrics[0].label, text: "", wide: false, query: { metric: v.metrics[0].key, aggregation: "latest", by: ["competitor"], filters: [], range: {} } });

  return (
    <div className="space-y-6">
      <AskData projectId={projectId} vocabulary={v} onAdd={id ? add : undefined} onDesigned={(d) => { setChosen(d); setDraft(undefined); void qc.invalidateQueries({ queryKey: ["dashboards", projectId] }); }} />
      <ErrorBox error={board.error ?? create.error ?? save.error ?? remove.error} />
      {!list.data.length && <Empty><p>{t("dash.none")}</p><Button className="mt-4" disabled={create.isPending} onClick={() => create.mutate()}>{t("dash.create")}</Button></Empty>}
      {spec && (
        <div className="flex flex-wrap items-end gap-3">
          {draft ? <div className="min-w-56 grow"><Field label={t("dash.title")}><Input value={spec.title} maxLength={160} onChange={(e) => setDraft({ ...draft, spec: { ...spec, title: e.target.value } })} /></Field></div> : <>
            <Field label={t("dash.choose")}><Select value={id} onChange={(e) => setChosen(e.target.value)}>{list.data.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}</Select></Field>
            {(["country", "competitor"] as const).map((f) => (
              <Field key={f} label={t(`col.${f}`)}><Select value={filters[f]} onChange={(e) => setFilters({ ...filters, [f]: e.target.value })}><option value="">{t("dash.all")}</option>{(v.values[f] ?? []).map((x) => <option key={x}>{x}</option>)}</Select></Field>
            ))}
            <Field label={t("dash.period")}><Select value={filters.days} onChange={(e) => setFilters({ ...filters, days: e.target.value })}><option value="">{t("dash.asSet")}</option>{[7, 30, 90, 365].map((n) => <option key={n} value={n}>{t("dash.lastN", { n })}</option>)}</Select></Field>
          </>}
          <div className="ms-auto flex flex-wrap gap-2">
            {draft ? <>
              <Button variant="secondary" onClick={() => setWidgets([...widgets, blank()])}>{t("dash.add")}</Button>
              <Button variant="danger" onClick={() => remove.mutate()}>{t("dash.delete")}</Button>
              <Button variant="secondary" onClick={() => setDraft(undefined)}>{t("dash.cancel")}</Button>
              <Button disabled={save.isPending} onClick={() => save.mutate(draft)}>{t("dash.save")}</Button>
            </> : <>
              <Button variant="secondary" disabled={create.isPending} onClick={() => create.mutate()}>{t("dash.create")}</Button>
              <Button onClick={start}>{t("dash.edit")}</Button>
            </>}
          </div>
        </div>
      )}
      {draft && <p className="text-xs text-muted-foreground">{t("dash.dragHint")}</p>}
      <div className="grid gap-4 md:grid-cols-6">
        {widgets.map((w, i) => (
          <div key={w.id} data-widget={w.title} draggable={!!draft} onDragStart={() => setDragged(i)} onDragEnd={() => setDragged(undefined)}
            onDragOver={(e) => { if (draft) e.preventDefault(); }} onDrop={() => { if (dragged !== undefined) setWidgets(move(widgets, dragged, i)); setDragged(undefined); }}
            className={cn("min-w-0", w.wide ? "md:col-span-6" : w.type === "kpi" ? "md:col-span-2" : "md:col-span-3", draft && "cursor-move", dragged === i && "opacity-50")}>
            {draft && <WidgetForm widget={w} vocabulary={v} onChange={(n) => setWidgets(widgets.map((x) => (x.id === w.id ? n : x)))} />}
            <WidgetCard widget={w} projectId={projectId} vocabulary={v} query={draft || !w.query ? undefined : narrow(w.query, filters)} actions={draft && (
              <div className="flex">
                <Button variant="ghost" size="icon" aria-label={`${t("dash.earlier")}: ${w.title}`} disabled={i === 0} onClick={() => setWidgets(move(widgets, i, i - 1))}><ArrowUp /></Button>
                <Button variant="ghost" size="icon" aria-label={`${t("dash.later")}: ${w.title}`} disabled={i === widgets.length - 1} onClick={() => setWidgets(move(widgets, i, i + 1))}><ArrowDown /></Button>
                <Button variant="ghost" size="icon" aria-label={`${t("common.remove")}: ${w.title}`} onClick={() => setWidgets(widgets.filter((x) => x.id !== w.id))}><Trash2 /></Button>
              </div>)} />
          </div>
        ))}
      </div>
      {board.data && !draft && <p className="text-xs text-muted-foreground">{t("dash.version", { n: board.data.version })}</p>}
    </div>
  );
}
