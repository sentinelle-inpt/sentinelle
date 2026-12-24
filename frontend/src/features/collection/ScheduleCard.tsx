import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type Schedule } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input, Select, fmtDate } from "../../components/ui";
import { currentLanguage } from "../../i18n";

type Spec = Required<Schedule["spec"]>;
const EVERY = ["hourly", "daily", "weekly", "monthly"] as const;
const DEFAULT: Spec = { frequency: "daily", hour: 6, minute: 0, weekday: 0, day: 1 };

export default function ScheduleCard({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const key = ["schedule", projectId];
  const saved = useQuery({ queryKey: key, queryFn: () => api.get<Schedule | null>(`/api/projects/${projectId}/schedule`) });
  const [draft, setDraft] = useState<{ spec: Spec; enabled: boolean }>();
  const { spec, enabled } = draft ?? { spec: { ...DEFAULT, ...saved.data?.spec }, enabled: saved.data?.enabled ?? false };
  const change = (part: Partial<Spec>) => setDraft({ spec: { ...spec, ...part }, enabled });
  const save = useMutation({
    mutationFn: () => api.put<Schedule>(`/api/projects/${projectId}/schedule`, { spec, enabled }),
    onSuccess: (s) => { qc.setQueryData(key, s); setDraft(undefined); void qc.invalidateQueries({ queryKey: ["configs", projectId] }); },
  });
  const day = (i: number) => new Date(Date.UTC(2024, 0, 1 + i)).toLocaleDateString(currentLanguage().locale, { weekday: "long", timeZone: "UTC" });   // 1 January 2024: a Monday
  const s = saved.data;
  return (
    <Card title={t("collection.schedule")}>
      <div className="space-y-4">
        <label className="flex items-center gap-2 text-sm font-medium">
          <input type="checkbox" className="size-4 accent-primary" checked={enabled} onChange={(e) => setDraft({ spec, enabled: e.target.checked })} />{t("collection.enabled")}
        </label>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("planField.frequency")}>
            <Select value={spec.frequency} onChange={(e) => change({ frequency: e.target.value as Spec["frequency"] })}>{EVERY.map((f) => <option key={f} value={f}>{t(`frequency.${f}`)}</option>)}</Select>
          </Field>
          {spec.frequency === "weekly" && <Field label={t("collection.weekday")}><Select value={spec.weekday} onChange={(e) => change({ weekday: +e.target.value })}>{[0, 1, 2, 3, 4, 5, 6].map((i) => <option key={i} value={i}>{day(i)}</option>)}</Select></Field>}
          {spec.frequency === "monthly" && <Field label={t("collection.day")}><Input type="number" min={1} max={28} value={spec.day} onChange={(e) => change({ day: +e.target.value })} /></Field>}
          {spec.frequency !== "hourly" && <Field label={t("planField.hour")}><Input type="number" min={0} max={23} value={spec.hour} onChange={(e) => change({ hour: +e.target.value })} /></Field>}
          <Field label={t("planField.minute")}><Input type="number" min={0} max={59} value={spec.minute} onChange={(e) => change({ minute: +e.target.value })} /></Field>
        </div>
        <p className="text-sm text-muted-foreground">
          {s?.enabled && s.next_run_at ? t("collection.next", { date: fmtDate(s.next_run_at) }) : t("collection.off")} {s && t("collection.scheduleHint", { zone: s.timezone })}
          {s?.last_result && <span className="block">{fmtDate(s.last_run_at)}: {s.last_result}</span>}
        </p>
        <ErrorBox error={saved.error ?? save.error} />
        <Button disabled={!draft || save.isPending} onClick={() => save.mutate()}>{t("collection.save")}</Button>
      </div>
    </Card>
  );
}
