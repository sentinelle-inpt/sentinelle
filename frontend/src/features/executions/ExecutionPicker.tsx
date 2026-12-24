// Lets every results tab say which execution it shows (R-14: which run produced this?).
import type { Execution } from "../../api/client";
import { useTranslation } from "react-i18next";
import { Select, fmtDate } from "../../components/ui";

export default function ExecutionPicker({ list, value, onChange }: { list: Execution[]; value?: string; onChange: (id: string) => void }) {
  const { t } = useTranslation();
  return (
    <label className="flex items-center gap-2 text-sm text-muted-foreground">
      {t("runs.run")}
      <Select className="!w-auto max-w-md" value={value} onChange={(e) => onChange(e.target.value)}>
        {list.map((e) => (
          <option key={e.id} value={e.id}>
            {fmtDate(e.created_at)} · {t("project.config", { version: e.config_version })} · {t(`status.${e.status}`)}
          </option>
        ))}
      </Select>
    </label>
  );
}
