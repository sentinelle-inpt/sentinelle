import { useState, useEffect, useRef, type PointerEvent } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, type Project } from '../../api/client'
import Jewel from '../../components/Jewel'
import {
  Button,
  useAction,
  Badge,
  Empty,
  ErrorBox,
  Icon,
} from '../../components/ui'

const modes = ['gallery', 'grid', 'list'] as const
type Mode = (typeof modes)[number]
const pad = (n: number) => String(n).padStart(2, '0')
const projectPath = (p: Project) => '/projects/' + p.id + '/overview'
const date = (p: Project) =>
  new Date(p.updated_at).toLocaleDateString('en-GB', { dateStyle: 'medium' })
const genres = [
  /smartphone|mobile|phone/i,
  /fashion|clothes|retail|apparel/i,
  /fibre|broadband|telecom|internet/i,
  /food|coffee|café|restaurant/i,
  /laptop|computer|tech|pc /i,
  /skincare|beauty|cosmetic/i,
]
function artwork(p: Project) {
  const i = genres.findIndex((re) => re.test(p.name + ' ' + p.industry))
  return i === -1 ? 'artOther' : 'art' + i
}

function Gallery({
  projects,
  source,
}: {
  projects: Project[]
  source: Project[]
}) {
  const [position, setPosition] = useState(0)
  const stage = useRef<HTMLDivElement>(null)
  const drag = useRef<{ x: number; id: number } | null>(null)
  const suppress = useRef(false)
  const count = projects.length
  const selected = position % count
  const project = projects[selected]
  function shift(offset: number) {
    setPosition((p) => (p + offset + count) % count)
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        (e.target instanceof Element &&
          e.target.closest('input,textarea,select,[contenteditable]'))
      )
        return
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        e.preventDefault()
        setPosition(
          (p) => (p + (e.key === 'ArrowRight' ? 1 : -1) + count) % count,
        )
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [count])
  function down(e: PointerEvent<HTMLDivElement>) {
    suppress.current = false
    if (!e.isPrimary || count < 2 || e.button !== 0) return
    drag.current = { x: e.clientX, id: e.pointerId }
  }
  function move(e: PointerEvent<HTMLDivElement>) {
    const el = e.currentTarget
    if (drag.current && drag.current.id === e.pointerId) {
      const distance = e.clientX - drag.current.x
      if (Math.abs(distance) > 7) {
        el.setPointerCapture(e.pointerId)
        suppress.current = true
        el.classList.add('dragging')
        el.style.setProperty(
          '--travel',
          Math.max(-140, Math.min(140, distance * 0.65)) + 'px',
        )
      }
    } else if (e.pointerType === 'mouse') {
      const box = el.getBoundingClientRect()
      el.style.setProperty(
        '--tilt',
        ((e.clientX - box.left) / box.width - 0.5) * 12 + 'deg',
      )
      el.style.setProperty(
        '--shine',
        ((e.clientX - box.left) / box.width) * 80 + 10 + '%',
      )
    }
  }
  function finish(e: PointerEvent<HTMLDivElement>) {
    if (drag.current?.id !== e.pointerId) return
    const dx = e.clientX - drag.current.x
    drag.current = null
    e.currentTarget.classList.remove('dragging')
    e.currentTarget.style.removeProperty('--travel')
    if (e.type === 'pointerup' && Math.abs(dx) > 35) shift(dx < 0 ? 1 : -1)
  }
  return (
    <section
      className="galleryStage"
      aria-label="Project gallery"
      aria-roledescription="carousel"
    >
      <div
        className="shelf"
        ref={stage}
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={finish}
        onPointerCancel={finish}
        onPointerLeave={(e) => {
          e.currentTarget.style.removeProperty('--tilt')
          e.currentTarget.style.removeProperty('--shine')
        }}
        onClickCapture={(e) => {
          if (suppress.current && e.detail) {
            e.preventDefault()
            e.stopPropagation()
            suppress.current = false
          }
        }}
        onDragStart={(e) => e.preventDefault()}
      >
        <div className="rail">
          {projects.map((p, i) => {
            let delta = (i - selected + count) % count
            if (delta > count / 2) delta -= count
            if (Math.abs(delta) > 2) return null
            const serial = source.indexOf(p) + 1
            return (
              <div className="slot" key={p.id} data-offset={delta}>
                {delta === 0 ? (
                  <Link
                    className="project front"
                    aria-label={'Open ' + p.name}
                    to={projectPath(p)}
                  >
                    <Jewel art={artwork(p)} no={serial} />
                  </Link>
                ) : (
                  <button
                    className="project neighbor"
                    tabIndex={-1}
                    aria-label={'Select ' + p.name}
                    onClick={() => shift(delta)}
                  >
                    <Jewel art={artwork(p)} no={serial} />
                  </button>
                )}
              </div>
            )
          })}
        </div>
      </div>
      <div className="galleryFooter">
        <div className="paging">
          <button
            aria-label="Previous project"
            disabled={count < 2}
            onClick={() => shift(-1)}
          >
            <Icon name="back" size={22} />
          </button>
          <span>
            {pad(selected + 1)} <i>/</i> {pad(count)}
          </span>
          <button
            aria-label="Next project"
            disabled={count < 2}
            onClick={() => shift(1)}
          >
            <Icon name="arrow" size={22} />
          </button>
        </div>
        <div aria-live="polite" aria-atomic="true" className="caption">
          <div key={project.id}>
            <div className="meta">
              <Badge value={project.status} />
              <span>{project.industry || 'Research'}</span>
              <span>{date(project)}</span>
            </div>
            <h2>
              <Link to={projectPath(project)}>{project.name}</Link>
            </h2>
            {project.description && <p>{project.description}</p>}
          </div>
        </div>
        <Link className="btn primary openCase" to={projectPath(project)}>
          Open project <Icon name="diagonal" />
        </Link>
      </div>
    </section>
  )
}

export default function ProjectsPage() {
  const {
    data = [],
    refetch,
    error,
    isLoading,
  } = useQuery({
    queryKey: ['projects'],
    queryFn: () => api.get<Project[]>('/api/projects'),
  })
  const [search, filter] = useState('')
  const [status, setStatus] = useState('All')
  const [mode, setMode] = useState<Mode>('gallery')
  const removal = useAction()
  const matches = data.filter(
    (p) =>
      (status === 'All' || status.toLowerCase() === p.status) &&
      (p.name + ' ' + p.industry + ' ' + p.description)
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  )
  return (
    <div className="archive">
      <div className="archiveTop">
        <h1>
          Project archive<sup>({pad(matches.length)})</sup>
        </h1>
        <div className="archiveTools">
          <label className="lookup">
            <Icon name="search" size={17} />
            <input
              type="search"
              aria-label="Search projects"
              placeholder="Search projects"
              value={search}
              onChange={(e) => filter(e.target.value)}
            />
          </label>
          <select
            className="filter"
            aria-label="Project status"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="All">All statuses</option>
            <option>Active</option>
            <option>Draft</option>
            <option>Archived</option>
          </select>
          <div className="modes">
            {modes.map((m) => (
              <button
                key={m}
                title={m + ' view'}
                aria-label={m + ' view'}
                aria-pressed={m === mode}
                onClick={() => setMode(m)}
              >
                <Icon name={m} />
              </button>
            ))}
          </div>
        </div>
        <Link className="btn primary createProject" to="/projects/new">
          <Icon name="plus" />
          New project
        </Link>
      </div>
      <ErrorBox error={error || removal.error} />
      {isLoading ? (
        <p className="empty">Loading projects…</p>
      ) : !matches.length ? (
        <Empty>
          {data.length ? (
            <>
              <p>No matching projects.</p>
              <button
                className="textLink"
                onClick={() => {
                  filter('')
                  setStatus('All')
                }}
              >
                Clear filters
              </button>
            </>
          ) : (
            'Select New project to define your first research goal.'
          )}
        </Empty>
      ) : mode === 'gallery' ? (
        <Gallery key={status + search} projects={matches} source={data} />
      ) : (
        <div className={'catalog ' + mode + 'Mode'}>
          {matches.map((p) => {
            const no = data.indexOf(p) + 1
            return (
              <div key={p.id} className="catalogRow">
                <Link className="project" to={projectPath(p)}>
                  <div className="catalogCover">
                    <Jewel art={artwork(p)} no={no} />
                  </div>
                  <div className="catalogName">
                    <small>
                      {pad(no)} / {p.industry || 'Research'}
                    </small>
                    <h2>{p.name}</h2>
                  </div>
                  <Badge value={p.status} />
                  <small>{date(p)}</small>
                  <Icon name="diagonal" size={20} />
                </Link>
                {mode === 'list' && (
                  <Button
                    variant="danger"
                    aria-label={'Delete ' + p.name}
                    disabled={removal.busy}
                    onClick={() => {
                      if (
                        confirm(
                          'Permanently delete ' + p.name + ' and its history?',
                        )
                      )
                        removal.run(async () => {
                          await api.del('/api/projects/' + p.id)
                          await refetch()
                        })
                    }}
                  >
                    Delete
                  </Button>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
