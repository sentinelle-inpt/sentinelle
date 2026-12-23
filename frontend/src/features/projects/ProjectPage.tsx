import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, type Overview } from '../../api/client'
import { Badge, ErrorBox, Icon } from '../../components/ui'
import ConfigTab from './ConfigTab'
import OverviewTab from './OverviewTab'
import ExecutionsTab from '../executions/ExecutionsTab'
import DataExplorerTab from '../data-explorer/DataExplorerTab'
import AnalysisTab from '../analysis/AnalysisTab'
import ReportsTab from '../reports/ReportsTab'
import { active } from '../executions/useExecutions'

export type TabProps = {
  projectId: string
  executionId?: string
  setExecutionId: (id: string) => void
}
const areas = {
  overview: 'Overview',
  configuration: 'Configuration & Sources',
  executions: 'Executions',
  data: 'Data Explorer',
  analysis: 'Analysis',
  reports: 'Reports',
}

export default function ProjectPage({
  projectId,
  tab,
}: {
  projectId: string
  tab: string
}) {
  const { search } = useLocation()
  const nav = useNavigate()
  const root = '/projects/' + projectId + '/'
  const executionId = new URLSearchParams(search).get('run') || undefined
  const shared = {
    projectId,
    executionId,
    setExecutionId: (id: string) =>
      nav(root + tab + '?run=' + encodeURIComponent(id), { replace: true }),
  }
  const { data, error } = useQuery({
    queryKey: ['overview', projectId],
    queryFn: () =>
      api.get<Overview>('/api/projects/' + projectId + '/overview'),
    refetchInterval: (q) =>
      active(q.state.data?.latest_execution ?? undefined) ? 2000 : false,
  })
  const views = {
    configuration: <ConfigTab projectId={projectId} />,
    executions: <ExecutionsTab {...shared} />,
    data: <DataExplorerTab {...shared} />,
    analysis: <AnalysisTab {...shared} />,
    reports: <ReportsTab {...shared} />,
  }
  return (
    <div className="stack page projectDashboard">
      <Link className="back" to="/projects">
        <Icon name="back" />
        Projects
      </Link>
      <ErrorBox error={error} />
      {data && (
        <>
          <div className="projectHeading">
            <h1>{data.project.name}</h1>
            <div className="row projectContext">
              <Badge value={data.project.status} />
              <small>Current configuration v{data.config_version ?? '—'}</small>
            </div>
          </div>
          <nav className="tabs" aria-label="Project sections">
            {Object.entries(areas).map(([path, title]) => (
              <Link
                key={path}
                to={root + path + search}
                aria-current={tab === path ? 'page' : undefined}
              >
                {title}
              </Link>
            ))}
          </nav>
          {Object.hasOwn(views, tab) ? (
            views[tab as keyof typeof views]
          ) : (
            <OverviewTab {...shared} overview={data} />
          )}
        </>
      )}
    </div>
  )
}
