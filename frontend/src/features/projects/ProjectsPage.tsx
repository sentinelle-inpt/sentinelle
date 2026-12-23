// Workspace dashboard: the user's projects (owner: M2).
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, type Project } from "../../api/client";
import { Badge, Button, Empty, ErrorBox, fmtDate } from "../../components/ui";

export default function ProjectsPage() {
  const { data, error, isLoading } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Projects</h1>
          <p className="text-sm text-slate-500">Each project has its own objectives, sources, executions and results.</p>
        </div>
        <Link to="/projects/new"><Button>New project</Button></Link>
      </div>
      <ErrorBox error={error} />
      {isLoading && <p className="text-sm text-slate-500">Loading…</p>}
      {data?.length === 0 && <Empty>No project yet. Create one, or run <code>python -m app.seed</code> to load the demo.</Empty>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((p) => (
          <Link key={p.id} to={`/projects/${p.id}`} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300 hover:shadow">
            <div className="flex items-start justify-between gap-2">
              <h2 className="font-semibold text-slate-900">{p.name}</h2>
              <Badge value={p.status} />
            </div>
            <p className="mt-2 line-clamp-2 text-sm text-slate-600">{p.description || "No description"}</p>
            <p className="mt-3 text-xs text-slate-400">Updated {fmtDate(p.updated_at)}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
