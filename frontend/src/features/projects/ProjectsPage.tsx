// Project archive (owner: M2): Boudli's gallery, grid and list, with search and a status filter.
import { useEffect, useRef, useState, type PointerEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, ArrowUpRight, GalleryHorizontal, LayoutGrid, List, Plus, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api, type Project } from "../../api/client";
import "../../app/archive.css";
import Jewel from "../../components/Jewel";
import { Badge, Button, buttonStyles, Empty, ErrorBox, Skeleton, fmtDate } from "../../components/ui";

const MODES = [["gallery", GalleryHorizontal], ["grid", LayoutGrid], ["list", List]] as const;
type Mode = (typeof MODES)[number][0];
const STATUSES = ["active", "draft", "archived"] as const;
const pad = (n: number) => String(n).padStart(2, "0");
const pathOf = (p: Project) => `/projects/${p.id}`;

// Which of the six covers suits the project; an abstract one otherwise.
const GENRES = [
  /smartphone|mobile|phone|téléphon|هاتف|هواتف/i, /fashion|cloth|retail|apparel|vêtement/i,
  /fibre|broadband|telecom|télécom|internet/i, /food|coffee|café|restaurant/i,
  /laptop|computer|ordinateur|tech|software|saas|pc /i, /skincare|beauty|beauté|cosm[eé]ti/i,
];
function artwork(p: Project) {
  const i = GENRES.findIndex((re) => re.test(`${p.name} ${p.industry}`));
  return i === -1 ? "artOther" : `art${i}`;
}

function Gallery({ projects, source }: { projects: Project[]; source: Project[] }) {
  const { t } = useTranslation();
  const [position, setPosition] = useState(0);
  const drag = useRef<{ x: number; id: number } | null>(null);
  const suppress = useRef(false);                    // a drag must not count as a click
  const count = projects.length;
  const selected = position % count;
  const project = projects[selected];
  const shift = (by: number) => setPosition((p) => (p + by + count) % count);

  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.defaultPrevented || e.altKey || e.metaKey || e.ctrlKey || (e.key !== "ArrowRight" && e.key !== "ArrowLeft")) return;
      if (e.target instanceof Element && e.target.closest("input,textarea,select,[contenteditable],[role=menu],[role=dialog]")) return;
      e.preventDefault();
      setPosition((p) => (p + (e.key === "ArrowRight" ? 1 : -1) + count) % count);
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [count]);

  function down(e: PointerEvent<HTMLDivElement>) {
    suppress.current = false;
    if (e.isPrimary && count > 1 && e.button === 0) drag.current = { x: e.clientX, id: e.pointerId };
  }
  function move(e: PointerEvent<HTMLDivElement>) {
    const el = e.currentTarget;
    if (drag.current?.id === e.pointerId) {
      const distance = e.clientX - drag.current.x;
      if (Math.abs(distance) <= 7) return;
      el.setPointerCapture(e.pointerId);
      suppress.current = true;
      el.classList.add("dragging");
      el.style.setProperty("--travel", `${Math.max(-140, Math.min(140, distance * 0.65))}px`);
    } else if (e.pointerType === "mouse") {
      const box = el.getBoundingClientRect(), x = (e.clientX - box.left) / box.width;
      el.style.setProperty("--tilt", `${(x - 0.5) * 12}deg`);
      el.style.setProperty("--shine", `${x * 80 + 10}%`);
    }
  }
  function finish(e: PointerEvent<HTMLDivElement>) {
    if (drag.current?.id !== e.pointerId) return;
    const dx = e.clientX - drag.current.x;
    drag.current = null;
    e.currentTarget.classList.remove("dragging");
    e.currentTarget.style.removeProperty("--travel");
    if (e.type === "pointerup" && Math.abs(dx) > 35) shift(dx < 0 ? 1 : -1);
  }

  return (
    <section className="galleryStage" aria-label={t("archive.gallery")}>
      <div className="shelf" dir="ltr" onPointerDown={down} onPointerMove={move} onPointerUp={finish} onPointerCancel={finish}
        onPointerLeave={(e) => { e.currentTarget.style.removeProperty("--tilt"); e.currentTarget.style.removeProperty("--shine"); }}
        onClickCapture={(e) => {
          if (suppress.current && e.detail) { e.preventDefault(); e.stopPropagation(); suppress.current = false; }
        }}
        onDragStart={(e) => e.preventDefault()}>
        <div className="rail">
          {projects.map((p, i) => {
            let delta = (i - selected + count) % count;
            if (delta > count / 2) delta -= count;
            if (Math.abs(delta) > 2) return null;
            const cover = <Jewel art={artwork(p)} no={source.indexOf(p) + 1} />;
            return (
              <div className="slot" key={p.id} data-offset={delta}>
                {delta === 0
                  ? <Link className="project front" aria-label={t("archive.openNamed", { name: p.name })} to={pathOf(p)}>{cover}</Link>
                  : <button type="button" className="project neighbor" tabIndex={-1} aria-label={t("archive.select", { name: p.name })} onClick={() => shift(delta)}>{cover}</button>}
              </div>
            );
          })}
        </div>
      </div>
      <div className="galleryFooter">
        <div className="paging" dir="ltr">
          <button type="button" aria-label={t("archive.previous")} disabled={count < 2} onClick={() => shift(-1)}><ArrowLeft aria-hidden /></button>
          <span>{pad(selected + 1)} / {pad(count)}</span>
          <button type="button" aria-label={t("archive.next")} disabled={count < 2} onClick={() => shift(1)}><ArrowRight aria-hidden /></button>
        </div>
        <div aria-live="polite" aria-atomic="true" className="caption">
          <div className="meta"><Badge value={project.status} />{project.industry && <bdi>{project.industry}</bdi>}<span>{fmtDate(project.updated_at)}</span></div>
          <h2><Link dir="auto" to={pathOf(project)}>{project.name}</Link></h2>
          {project.description && <p dir="auto" className="line-clamp-2 text-muted-foreground">{project.description}</p>}
        </div>
        <Link className={buttonStyles({ className: "openCase" })} to={pathOf(project)}>{t("archive.open")}<ArrowUpRight aria-hidden className="rtl:-scale-x-100" /></Link>
      </div>
    </section>
  );
}

export default function ProjectsPage() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [mode, setMode] = useState<Mode>("gallery");
  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/api/projects/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects"] }),
  });
  const all = data ?? [];
  const words = search.trim().toLowerCase();
  const matches = all.filter((p) => (!status || p.status === status)
    && `${p.name} ${p.industry} ${p.description}`.toLowerCase().includes(words));

  return (
    <div className="archive">
      <div className="archiveTop">
        <h1>{t("nav.projects")}<sup>({pad(matches.length)})</sup></h1>
        <div className="archiveTools">
          <label className="lookup">
            <Search aria-hidden className="size-4" />
            <input type="search" aria-label={t("archive.search")} placeholder={t("archive.search")} value={search} onChange={(e) => setSearch(e.target.value)} />
          </label>
          <select className="rounded-md bg-transparent py-2 text-sm" aria-label={t("common.status")} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">{t("archive.allStatuses")}</option>
            {STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
          </select>
          <div className="modes">
            {MODES.map(([m, Icon]) => (
              <button key={m} type="button" title={t(`archive.${m}`)} aria-label={t(`archive.${m}`)} aria-pressed={m === mode} onClick={() => setMode(m)}><Icon aria-hidden className="size-4" /></button>
            ))}
          </div>
        </div>
        <Link to="/projects/new" className={buttonStyles()}><Plus />{t("projects.new")}</Link>
      </div>
      <ErrorBox error={error ?? remove.error} />
      {isLoading ? <Skeleton className="mt-8 h-96" />
        : !data ? null
        : !all.length ? <Empty>{t("projects.empty")}</Empty>
        : !matches.length ? (
          <Empty>
            <p className="mb-3">{t("archive.noMatch")}</p>
            <Button variant="secondary" onClick={() => { setSearch(""); setStatus(""); }}>{t("archive.clear")}</Button>
          </Empty>
        ) : mode === "gallery" ? <Gallery key={status + search} projects={matches} source={all} />
        : (
          <div className={`catalog ${mode}Mode`}>
            {matches.map((p) => {
              const no = all.indexOf(p) + 1;
              return (
                <div key={p.id} className="catalogRow">
                  <Link className="project" to={pathOf(p)}>
                    <div className="catalogCover"><Jewel art={artwork(p)} no={no} /></div>
                    <div className="catalogName">
                      <small>{pad(no)}{p.industry && <> / <bdi>{p.industry}</bdi></>}</small>
                      <h2 dir="auto">{p.name}</h2>
                    </div>
                    <Badge value={p.status} />
                    <small>{fmtDate(p.updated_at)}</small>
                    <ArrowUpRight aria-hidden className="size-5 rtl:-scale-x-100" />
                  </Link>
                  {mode === "list" && (
                    <Button variant="danger" aria-label={t("archive.deleteNamed", { name: p.name })} disabled={remove.isPending}
                      onClick={() => { if (confirm(t("archive.confirmDelete", { name: p.name }))) remove.mutate(p.id); }}>{t("archive.delete")}</Button>
                  )}
                </div>
              );
            })}
          </div>
        )}
    </div>
  );
}
