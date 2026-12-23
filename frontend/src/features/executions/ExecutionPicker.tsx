// Lets every results tab say which execution it shows (R-14: which run produced this?).
import type { Execution } from "../../api/client";
import { Select, fmtDate } from "../../components/ui";

export default function ExecutionPicker({ list, value, onChange }: { list: Execution[]; value?: string; onChange: (id: string) => void }) {
  return (
    <label className="flex items-center gap-2 text-sm text-slate-600">
      Execution
      <Select className="!w-auto max-w-md" value={value} onChange={(e) => onChange(e.target.value)}>
        {list.map((e) => (
          <option key={e.id} value={e.id}>
            {fmtDate(e.created_at)} · config v{e.config_version} · {e.status.replace(/_/g, " ")}
          </option>
        ))}
      </Select>
    </label>
  );
}
