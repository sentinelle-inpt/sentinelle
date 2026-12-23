import Landing from './Landing'
import Wordmark from './Wordmark'
import './workspace.css'
import { Navigate, Link, useLocation, useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type S, token } from '../api/client'
import { Icon } from '../components/ui'
import LoginPage from '../features/auth/LoginPage'
import ProjectsPage from '../features/projects/ProjectsPage'
import ProjectPage from '../features/projects/ProjectPage'
import WizardPage from '../features/wizard/WizardPage'

export default function App() {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const { pathname } = useLocation()
  const [, section, id, tab] = pathname.split('/')
  const profile = useQuery({
    queryKey: ['profile'],
    enabled:
      !!token.get() &&
      section === 'projects' &&
      import.meta.env.MODE !== 'rehearsal',
    queryFn: () => api.get<S['UserOut']>('/api/auth/me'),
  })
  if (pathname === '/') return <Landing />
  if (pathname === '/login' || pathname === '/register')
    return <LoginPage key={pathname} register={pathname === '/register'} />
  if (!token.get()) return <Navigate to="/login" replace />
  if (section !== 'projects') return <Navigate to="/projects" replace />
  const inProject = section === 'projects' && id && id !== 'new'
  function logout() {
    token.set(null)
    cache.clear()
    navigate('/login', { replace: true })
  }
  return (
    <div className="workspace">
      <header className="workspaceHeader">
        <div className="wrap row">
          <Link aria-label="Home" to="/">
            <Wordmark />
          </Link>
          <Link className="navProjects" to="/projects">
            Projects
          </Link>
          <div className="spacer" />
          {import.meta.env.MODE === 'rehearsal' && (
            <span className="demo">Offline demo</span>
          )}
          {profile.data && (
            <small className="accountName">
              {profile.data.full_name || profile.data.email}
            </small>
          )}
          <button className="logout" onClick={logout} aria-label="Log out">
            <Icon name="logout" />
            <span>Log out</span>
          </button>
        </div>
      </header>
      <main
        className={
          inProject || pathname === '/projects/new' ? 'wrap' : 'archiveRoot'
        }
      >
        {inProject ? (
          <ProjectPage key={id} projectId={id} tab={tab || 'overview'} />
        ) : pathname === '/projects/new' ? (
          <WizardPage />
        ) : (
          <ProjectsPage />
        )}
      </main>
    </div>
  )
}
