// Application frame: sidebar, breadcrumbs, search, language, theme and account.
import { Suspense, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Dialog, DropdownMenu } from "radix-ui";
import { Check, ChevronRight, FolderKanban, House, Languages, Menu, Monitor, Moon, Plus, Search, Sun, UserRound } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api, token, type Overview, type User } from "../api/client";
import { Button, Skeleton } from "../components/ui";
import { LANGUAGES } from "../i18n";
import { cn } from "../lib/cn";
import { useTheme, type Theme } from "../lib/theme";
import CommandPalette from "./CommandPalette";

const THEMES: [Theme, typeof Sun][] = [["light", Sun], ["dark", Moon], ["system", Monitor]];

function MenuButton({ label, icon, children }: { label: string; icon: ReactNode; children: ReactNode }) {
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild><Button variant="ghost" size="icon" aria-label={label}>{icon}</Button></DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="end" sideOffset={6} className="z-50 min-w-44 rounded-lg border bg-popover p-1 text-foreground shadow-lg">{children}</DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
const menuItem = "flex items-center gap-2 rounded-md px-2.5 py-2 text-sm outline-none data-[highlighted]:bg-muted [&_svg]:size-4";

export function LanguageMenu() {
  const { t, i18n } = useTranslation();
  return (
    <MenuButton label={t("nav.language")} icon={<Languages />}>
      {LANGUAGES.map((l) => (
        <DropdownMenu.Item key={l.code} lang={l.code} className={menuItem} onSelect={() => void i18n.changeLanguage(l.code)}>
          {l.label}{i18n.resolvedLanguage === l.code && <Check className="ms-auto" />}
        </DropdownMenu.Item>
      ))}
    </MenuButton>
  );
}

export function ThemeMenu() {
  const { t } = useTranslation();
  const { theme, setTheme } = useTheme();
  return (
    <MenuButton label={t("nav.theme")} icon={<><Sun className="dark:hidden" /><Moon className="hidden dark:block" /></>}>
      {THEMES.map(([id, Icon]) => (
        <DropdownMenu.Item key={id} className={menuItem} onSelect={() => setTheme(id)}>
          <Icon />{t(`theme.${id}`)}{theme === id && <Check className="ms-auto" />}
        </DropdownMenu.Item>
      ))}
    </MenuButton>
  );
}

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation();
  const link = ({ isActive }: { isActive: boolean }) =>
    cn("flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium [&_svg]:size-4",
      isActive ? "bg-accent text-accent-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground");
  return (
    <>
      <Link to="/" onClick={onNavigate} className="mb-6 flex items-center gap-2.5 px-3 text-lg font-semibold">
        <span aria-hidden className="grid size-8 place-items-center rounded-lg bg-primary text-sm text-primary-foreground">S</span>
        Sentinelle
      </Link>
      <nav aria-label={t("nav.main")} className="space-y-1">
        <NavLink to="/" end className={link} onClick={onNavigate}><House />{t("nav.home")}</NavLink>
        <NavLink to="/projects" className={link} onClick={onNavigate}><FolderKanban />{t("nav.projects")}</NavLink>
        <NavLink to="/projects/new" className="mt-4 flex items-center gap-2.5 rounded-md border border-dashed border-input px-3 py-2 text-sm hover:bg-muted [&_svg]:size-4" onClick={onNavigate}><Plus />{t("projects.new")}</NavLink>
      </nav>
    </>
  );
}

function Breadcrumbs() {
  const { t } = useTranslation();
  const [section, id, tab] = useLocation().pathname.split("/").filter(Boolean);
  const isProject = section === "projects" && !!id && id !== "new";
  const project = useQuery({ queryKey: ["overview", id], enabled: isProject, queryFn: () => api.get<Overview>(`/api/projects/${id}/overview`) });
  const crumbs: [string, string][] = [[t("nav.home"), "/"]];
  if (section === "projects") crumbs.push([t("nav.projects"), "/projects"]);
  if (id === "new") crumbs.push([t("projects.new"), "/projects/new"]);
  if (isProject) crumbs.push([project.data?.project.name ?? "…", `/projects/${id}`]);
  if (isProject && tab) crumbs.push([t(`tabs.${tab}`, { defaultValue: tab }), `/projects/${id}/${tab}`]);
  return (
    <nav aria-label={t("nav.breadcrumbs")} className="hidden min-w-0 flex-1 md:block">
      <ol className="flex items-center gap-1.5 text-sm text-muted-foreground">
        {crumbs.map(([label, to], i) => (
          <li key={to} className="flex min-w-0 items-center gap-1.5">
            {i > 0 && <ChevronRight aria-hidden className="size-3.5 shrink-0 rtl:rotate-180" />}
            {i === crumbs.length - 1 ? <span aria-current="page" className="truncate text-foreground">{label}</span>
              : <Link to={to} className="truncate hover:text-foreground">{label}</Link>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export default function Shell() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [palette, setPalette] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const me = useQuery({ queryKey: ["me"], queryFn: () => api.get<User>("/api/auth/me"), staleTime: Infinity });
  const logout = () => { token.set(null); qc.clear(); nav("/login"); };

  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only z-50 rounded-md bg-primary px-4 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:start-4 focus:top-4">{t("nav.skip")}</a>
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 border-e bg-sidebar p-4 lg:block"><Nav /></aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b bg-background/90 px-4 backdrop-blur lg:px-8">
          <Dialog.Root open={drawer} onOpenChange={setDrawer}>
            <Dialog.Trigger asChild><Button variant="ghost" size="icon" className="lg:hidden" aria-label={t("nav.menu")}><Menu /></Button></Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-40 bg-black/50" />
              <Dialog.Content aria-describedby={undefined} className="fixed inset-y-0 start-0 z-50 w-64 border-e bg-sidebar p-4">
                <Dialog.Title className="sr-only">{t("nav.menu")}</Dialog.Title>
                <Nav onNavigate={() => setDrawer(false)} />
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          <Breadcrumbs />
          <div className="ms-auto flex items-center gap-1">
            <Button variant="secondary" className="px-3 font-normal text-muted-foreground" onClick={() => setPalette(true)}>
              <Search /><span className="sr-only sm:not-sr-only">{t("palette.open")}</span>
              <kbd className="hidden rounded border bg-muted px-1.5 text-xs sm:inline">Ctrl K</kbd>
            </Button>
            <LanguageMenu />
            <ThemeMenu />
            <MenuButton label={t("nav.account")} icon={<UserRound />}>
              <p className="border-b px-2.5 py-2 text-sm"><span className="block font-medium">{me.data?.full_name || "—"}</span><span className="text-xs text-muted-foreground">{me.data?.email}</span></p>
              <DropdownMenu.Item className={cn(menuItem, "mt-1")} onSelect={logout}>{t("nav.logout")}</DropdownMenu.Item>
            </MenuButton>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 outline-none lg:px-8">
          <Suspense fallback={<div className="space-y-4"><Skeleton className="h-8 w-64" /><Skeleton className="h-64" /></div>}><Outlet /></Suspense>
        </main>
      </div>
      <CommandPalette open={palette} setOpen={setPalette} />
    </div>
  );
}
