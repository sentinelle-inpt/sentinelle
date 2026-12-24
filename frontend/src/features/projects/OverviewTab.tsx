// Overview: status, recent activity, key indicators (owner: P2).
import { Link } from "react-router-dom";
import type { Overview } from "../../api/client";
import { Badge, Card, Stat, fmtDate } from "../../components/ui";

export default function OverviewTab({ overview, projectId }: { overview?: Overview; projectId: string }) {
  if (!overview) return null;
  const last = overview.latest_execution;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-4">
        <Stat label="Sources" value={overview.sources} />
        <Stat label="Executions" value={overview.executions} />
        <Stat label="Configuration" value={overview.config_version ? `v${overview.config_version}` : "—"} sub="versioned, immutable once used" />
        <Stat label="Latest execution" value={last ? <Badge value={last.status} /> : "—"} sub={last ? fmtDate(last.created_at) : "never run"} />
      </div>
      <Card title="About this project">
        <p className="text-sm text-slate-700">{overview.project.description || "No description."}</p>
        {overview.project.industry && <p className="mt-2 text-sm text-slate-500">Market: {overview.project.industry}</p>}
        <div className="mt-4 flex gap-3 text-sm">
          <Link className="text-indigo-600 hover:underline" to={`/projects/${projectId}/executions`}>Run or monitor an execution →</Link>
          {last && <Link className="text-indigo-600 hover:underline" to={`/projects/${projectId}/analysis`}>See the latest analysis →</Link>}
        </div>
      </Card>
    </div>
  );
}
