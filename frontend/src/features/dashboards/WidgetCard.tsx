// One widget: the chart, and behind it the exact query, the figures and the records they come from.
import { useState, type ReactNode } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type QueryResult, type SemanticQuery, type SourceRow, type Vocabulary, type Widget } from "../../api/client";
import { Card, ErrorBox, Skeleton, Table, fmtDate, fmtNum } from "../../components/ui";
import Chart, { ResultTable } from "./Chart";
import { tidy } from "./shape";

function Behind({ base, query, result }: { base: string; query: SemanticQuery; result: QueryResult }) {
  const { t } = useTranslation();
  const rows = useQuery({ queryKey: ["behind", base, query], queryFn: () => api.post<SourceRow[]>(`${base}/query/records`, query) });
  return (
    <div className="mt-3 space-y-4">
      <ResultTable result={result} />
      <div><p className="mb-1 text-sm font-medium">{t("dash.query")}</p><pre dir="ltr" className="overflow-x-auto rounded-md bg-muted p-3 text-xs">{JSON.stringify(result.query, null, 1)}</pre></div>
      <ErrorBox error={rows.error} />
      {rows.data ? (
        <div><p className="mb-1 text-sm font-medium">{t("dash.behind")}</p>
          <Table head={[t("col.observed_at"), t("col.competitor"), t("col.item"), t("col.value"), t("col.source")]}>
            {rows.data.slice(0, 30).map((r) => (
              <tr key={r.raw_record_id + r.observed_at}>
                <td className="whitespace-nowrap px-3 py-1.5">{fmtDate(r.observed_at)}</td><td className="px-3 py-1.5"><bdi>{r.competitor ?? "—"}</bdi></td>
                <td className="px-3 py-1.5"><bdi>{[r.entity, r.variant, r.country].filter(Boolean).join(" · ")}</bdi></td>
                <td className="whitespace-nowrap px-3 py-1.5 text-end tabular-nums">{fmtNum(r.value)} {r.unit}</td>
                <td className="px-3 py-1.5">{/^https?:/.test(r.source_url) ? <a href={r.source_url} target="_blank" rel="noreferrer" className="text-primary hover:underline">{t("col.source")}</a> : "—"}</td>
              </tr>
            ))}
          </Table>
        </div>
      ) : <Skeleton className="h-16" />}
    </div>
  );
}

export default function WidgetCard({ widget, query, projectId, vocabulary, actions }:
  { widget: Widget; query?: SemanticQuery | null; projectId: string; vocabulary: Vocabulary; actions?: ReactNode }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const base = `/api/projects/${projectId}`, w = tidy(widget), q = query === undefined ? w.query : query;
  const r = useQuery({ queryKey: ["query", projectId, q], enabled: !!q, placeholderData: keepPreviousData, queryFn: () => api.post<QueryResult>(`${base}/query`, q) });
  return (
    <Card title={<bdi>{widget.title}</bdi>} actions={actions} className="h-full">
      {w.type === "text" && <p dir="auto" className="whitespace-pre-line text-sm leading-relaxed">{widget.text}</p>}
      <ErrorBox error={r.error} />
      {q && r.isPending && <Skeleton className="h-40" />}
      {q && r.data && !r.error && <>
        <Chart type={w.type} result={r.data} vocabulary={vocabulary} />
        {r.data.warnings?.map((x) => <p key={x} className="mt-2 text-xs text-warning">{x}</p>)}
        <details className="mt-3" onToggle={(e) => setOpen(e.currentTarget.open)}>
          <summary className="cursor-pointer text-xs text-muted-foreground hover:text-foreground">{t("dash.details")}</summary>
          {open && <Behind base={base} query={q} result={r.data} />}
        </details>
      </>}
    </Card>
  );
}
